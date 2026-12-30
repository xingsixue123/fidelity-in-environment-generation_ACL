`timescale 1 ps/1 ps

// Johnson counter: many full 8-state cycles, asynchronous resets at every phase (checked immediately).
module tb();
    logic rst_n;
    wire [3:0] Q_ref, Q_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .Q(Q_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .Q(Q_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_Q = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_Q && Q_ref !== 'x && Q_ref !== Q_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    // assert rst_n 2 ps after a falling edge, release it 1..3 or 6..8 ps after a later falling edge
    task automatic async_reset(input int cycles);
        #2 rst_n = 0;
        repeat (cycles) @(negedge clk);
        #($urandom_range(0, 1) ? $urandom_range(1, 3) : $urandom_range(6, 8)) rst_n = 1;
    endtask

    initial begin : stimulus
        rst_n = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        repeat (40) @(negedge clk);
        for (int i = 0; i < 30; i++) begin
            repeat ($urandom_range(1, 20)) @(negedge clk);
            async_reset($urandom_range(0, 2));
        end
        repeat (20) @(negedge clk);
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Q", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "Q");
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
