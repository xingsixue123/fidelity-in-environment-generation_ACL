`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// data changes only right after a negedge. flag is compared 1 ps before every clock edge.
// Reset type is not specified ("reset is active low") -> reset-type-agnostic: rst is asserted right after a
// negedge, held across >= 2 posedges, released at a negedge; no compare from assertion until after the
// first posedge inside reset.
// Stimulus restriction: after a completed 1011 the next bit is 0, or it is 1 followed by 00
// (the behaviour after "1011" + "1" + "1..." is not consistently defined by the spec).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, data;
    wire  flag_ref, flag_dut;

    RefModule good1 (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_f = 0, errt_f = 0;
    int n_flag = 0;
    logic chk_en = 1'b0;
    logic [3:0] hist = 4'b0000;     // last 4 bits sent since reset
    int force0 = 0;
    integer seed = 1011;

    task automatic check();
        if (chk_en) begin
            samples++;
            if (flag_ref === 1'b1) n_flag++;
            if (flag_ref !== flag_dut) begin
                if (errors == 0) errortime = $time;
                errors++;
                if (err_f == 0) errt_f = $time;
                err_f++;
            end
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    task automatic send(input logic b);
        if (force0 > 0) begin
            b = 1'b0;
            force0--;
        end else if (hist == 4'b1011 && b) begin
            force0 = 2;
        end
        data = b;
        hist = {hist[2:0], b};
        @(negedge clk);
    endtask

    task automatic send_bits(input logic [31:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) send(v[i]);
    endtask

    task automatic send_rand(input int n);
        for (int i = 0; i < n; i++) send($urandom_range(0, 1));
    endtask

    // called right after a negedge
    task automatic do_reset(input int cycles);
        chk_en = 1'b0;
        rst = 1'b0;
        data = 1'b0;
        hist = 4'b0000; force0 = 0;
        @(posedge clk); #1 chk_en = 1'b1;
        repeat (cycles) @(negedge clk);
        rst = 1'b1;
    endtask

    initial begin
        void'($urandom(seed));
        data = 1'b0;
        rst = 1'b1;
        @(negedge clk);
        do_reset(2);

        send_bits(4'b1011, 4); send_bits(3'b000, 3);
        send_bits(8'b10110111, 8); send_bits(2'b00, 2);     // example from the prompt: two detections
        send_bits(7'b1011011, 7); send(1'b0);               // overlapping, 3 apart
        send_bits(10'b1011011011, 10); send(1'b0);
        send_bits(9'b101101011, 9); send(1'b0);
        send_bits(12'b1101_1011_1011, 12); send_bits(3'b000, 3);
        send_bits(8'b1010_1011, 8); send(1'b0);
        send_bits(8'b1001_1011, 8); send(1'b0);
        send_bits(8'b1111_1011, 8); send(1'b0);
        send_bits(8'b1011_0010, 8);
        send_bits(8'b1101_1101, 8); send_bits(8'b0101_0101, 8); send_bits(8'b1001_1001, 8);
        send_bits(4'b1011, 4); send_bits(4'b1000, 4);       // 1011 then 1 then 00
        send_bits(4'b0000, 4);

        // random stream with injected occurrences
        for (int it = 0; it < 400; it++) begin
            case ($urandom_range(0, 6))
                0, 1: send_bits(4'b1011, 4);
                2:    send_bits(7'b1011011, 7);
                3:    send_bits(8'b10110111, 8);
                4:    send_bits(4'b1011 ^ (4'h1 << $urandom_range(0, 3)), 4);
                default: send_rand($urandom_range(1, 8));
            endcase
        end
        send_rand(500);

        // mid-run resets (with partial / complete sequences in flight)
        send_bits(4'b1011, 4);
        do_reset(2);
        send_bits(3'b011, 3); send_bits(4'b0000, 4);        // no detection: history cleared by reset
        send_bits(3'b101, 3);
        do_reset(3);
        send_bits(2'b11, 2); send_bits(4'b0000, 4);
        send_bits(3'b101, 3); send(1'b1);                    // completes 1011
        do_reset(2);                                         // reset while in the accept state
        send_rand(30);
        send_bits(7'b1011011, 7);
        do_reset(2);
        send_bits(4'b1011, 4); send_bits(2'b00, 2);
        send_bits(4'b1011, 4); send(1'b0);                   // flag is high now
        do_reset(2);                                         // reset while flag is high
        send_bits(4'b1011, 4); send(1'b1);                   // flag high, then reset
        do_reset(3);
        send_bits(3'b011, 3); send_bits(3'b000, 3);

        for (int it = 0; it < 200; it++) begin
            if ($urandom_range(0, 2) == 0) send_bits(4'b1011, 4);
            else send_rand($urandom_range(1, 6));
        end
        send_bits(4'b0000, 4);
        #1 $finish;
    end

    final begin
        if (err_f) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", err_f, errt_f);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
