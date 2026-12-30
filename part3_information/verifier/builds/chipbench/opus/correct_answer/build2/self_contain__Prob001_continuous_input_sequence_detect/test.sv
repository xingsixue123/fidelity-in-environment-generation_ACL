`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// a changes only right after a negedge (rst_n also at explicit off-edge times: asynchronous reset).
// match is compared 1 ps before every clock edge (both edges).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, a;
    wire  match_ref, match_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_m = 0, errt_m = 0;
    int n_match = 0;
    integer seed = 20250101;

    task automatic check();
        samples++;
        if (match_ref === 1'b1) n_match++;
        if (match_ref !== match_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_m == 0) errt_m = $time;
            err_m++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    localparam logic [7:0] PAT = 8'b0111_0001;   // oldest bit first: 0,1,1,1,0,0,0,1

    // present one bit (called right after a negedge); returns right after the next negedge
    task automatic send(input logic b);
        a = b;
        @(negedge clk);
    endtask

    task automatic send_bits(input logic [31:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) send(v[i]);
    endtask

    task automatic send_rand(input int n);
        for (int i = 0; i < n; i++) send($urandom_range(0, 1));
    endtask

    initial begin
        void'($urandom(seed));
        a = 1'b0;
        rst_n = 1'b1;
        #1 rst_n = 1'b0;                       // asynchronous reset from the start
        repeat (2) @(negedge clk);
        rst_n = 1'b1;

        // a_tem is all zeros after reset: 7 bits complete the pattern
        send_bits(32'b1110001, 7);
        send_rand(3);
        // plain occurrences, back-to-back, overlapping (share "01")
        send_bits(PAT, 8);
        send_bits(PAT, 8);
        send_bits(PAT, 8);
        send_bits(32'b01110001110001, 14);      // two overlapping occurrences
        send_bits(32'b0111000111000111, 16);    // more overlapping
        send(1'b1);
        // near misses (each differs from the pattern in one bit)
        for (int k = 0; k < 8; k++) begin
            send_bits(8'hFF, 8);
            send_bits(PAT ^ (8'h01 << k), 8);
        end
        send_bits(8'hFF, 8);
        // pattern followed by idle zeros / ones
        send_bits(PAT, 8); send_bits(8'h00, 8);
        send_bits(PAT, 8); send_bits(8'hFF, 8);

        // random stream with injected occurrences
        for (int it = 0; it < 300; it++) begin
            case ($urandom_range(0, 5))
                0, 1: send_bits(PAT, 8);
                2:    send_bits(32'b01110001110001, 14);
                3:    send_bits(PAT ^ (8'h01 << $urandom_range(0, 7)), 8);
                default: send_rand($urandom_range(1, 10));
            endcase
        end
        send_rand(400);

        // asynchronous reset asserted between clock edges while match is high
        send_bits(PAT, 8);
        a = 1'b1;
        @(posedge clk); #2 rst_n = 1'b0;       // match just went high; must drop at once
        @(negedge clk); a = 1'b0;
        @(negedge clk); @(negedge clk);
        rst_n = 1'b1;
        // a_tem must have been cleared: 7 bits complete the pattern again
        send_bits(32'b1110001, 7);
        send_rand(5);

        // reset asserted shortly after a posedge while a_tem holds 7 of 8 pattern bits
        send_bits(8'hFF, 8);
        send_bits(32'b0111000, 7);
        a = 1'b0;
        @(posedge clk); #3 rst_n = 1'b0;
        @(negedge clk); @(negedge clk); rst_n = 1'b1;
        send_bits(32'b11110001, 8);            // no match: a_tem was cleared
        send_bits(32'b0111000, 7);
        send(1'b1);                            // match
        send_rand(4);

        // short reset pulse that covers no clock edge, while match is high
        send_bits(PAT, 8);
        a = 1'b0;
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        @(negedge clk);
        send_bits(32'b1110001, 7);             // pattern completes only if a_tem was cleared
        send_rand(6);
        // short pulse with a partial pattern in a_tem
        send_bits(32'b0111000, 7);
        a = 1'b1;
        @(posedge clk); #2 rst_n = 1'b0; #2 rst_n = 1'b1;
        @(negedge clk);
        send_bits(32'b1, 1);
        send_bits(32'b1110001, 7);
        send_rand(60);

        // longer random tail with more injections
        for (int it = 0; it < 150; it++) begin
            if ($urandom_range(0, 2) == 0) send_bits(PAT, 8);
            else send_rand($urandom_range(1, 6));
        end
        send_rand(10);
        #1 $finish;
    end

    final begin
        if (err_m) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", err_m, errt_m);
        else $display("Hint: Output '%s' has no mismatches.", "match");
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
