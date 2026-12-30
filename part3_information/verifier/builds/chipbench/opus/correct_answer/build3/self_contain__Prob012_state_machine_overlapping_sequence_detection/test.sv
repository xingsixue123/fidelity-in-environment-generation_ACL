`timescale 1 ps/1 ps

// Overlapping 1011 detector: the prompt's example 10110111 (two detections), chains of overlapping
// occurrences (1011011011), occurrences followed by 1 (10111011: two detections), random bits.
// rst is active low but not specified as synchronous or asynchronous: it is held across a rising edge and outputs
// are not compared from its assertion until one rising edge in reset has passed.
module tb();
    logic rst;
    logic data;
    wire flag_ref, flag_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_flag = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_flag && flag_ref !== 'x && flag_ref !== flag_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    task automatic send(input logic [15:0] p, input int n);
        for (int i = n - 1; i >= 0; i--) begin data = p[i]; @(negedge clk); end
    endtask
    task automatic lenient_reset(input int cycles);
        rst = 0; chk_en = 0;
        @(posedge clk); #1 chk_en = 1;
        repeat (cycles) @(negedge clk);
        #3 rst = 1;
    endtask

    initial begin : stimulus
        rst = 0; data = 0;
        @(posedge clk); #1 chk_en = 1;
        @(negedge clk); #3 rst = 1;
        send(16'b011, 3); send(16'b0000, 4);      // first bits after reset: no detection
        send(16'b10110111, 8); send(16'b0000, 4);
        send(16'b1011011011, 10); send(16'b000, 3);
        send(16'b10111011, 8); send(16'b0, 1);
        send(16'b1011111011, 10); send(16'b00, 2);
        repeat (3000) begin
            case ($urandom_range(0, 7))
                0, 1: send(16'b1011, 4);
                2: send(16'b1011011, 7);
                3: send(16'b10111, 5);
                4: if ($urandom_range(0, 9) == 0) begin
                       @(negedge clk); lenient_reset($urandom_range(1, 2));
                       if ($urandom_range(0, 1)) send(16'b011, 3);   // first bits after reset: no 1 may be assumed
                   end
                default: send($urandom, 1);
            endcase
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
