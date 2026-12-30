`timescale 1 ps/1 ps

// Pulse synchronizer: clk_fast period 10 ps, clk_slow period 100 ps, slow rising edges 2 ps after a fast
// rising edge (edges never coincide). Single-cycle data_in pulses (driven at clk_fast falling edges) at every
// possible phase relative to clk_slow, separated by at least 45 fast cycles. data_out sampled 1 ps before every
// clk_fast edge. Asynchronous resets between edges (checked immediately).
module tb();
    logic clk_slow;
    logic rst_n;
    logic data_in;
    wire data_out_ref, data_out_dut;

    reg clk = 0;                       // clk_fast (also the pacing clock of the stimulus)
    initial forever #5 clk = ~clk;
    initial begin clk_slow = 0; #7; forever begin clk_slow = ~clk_slow; #50; end end

    RefModule good1 (.clk_fast(clk), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
    TopModule top_module1 (.clk_fast(clk), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_data_out = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_data_out && data_out_ref !== 'x && data_out_ref !== data_out_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    task automatic async_reset(input int cycles);
        #2 rst_n = 0;
        repeat (cycles) @(negedge clk);
        #3 rst_n = 1;
    endtask

    initial begin : stimulus
        rst_n = 0; data_in = 0;
        @(negedge clk); chk_en = 1;
        repeat (3) @(negedge clk);
        #3 rst_n = 1;
        repeat (20) @(negedge clk);
        for (int ph = 0; ph < 10; ph++) begin       // every phase relative to clk_slow
            data_in = 1; @(negedge clk); data_in = 0;
            repeat (50 + ph) @(negedge clk);
        end
        repeat (150) begin
            data_in = 1; @(negedge clk); data_in = 0;
            repeat ($urandom_range(45, 120)) @(negedge clk);
            if ($urandom_range(0, 15) == 0) begin
                data_in = 1; @(negedge clk); data_in = 0;
                repeat ($urandom_range(0, 25)) @(negedge clk);
                async_reset($urandom_range(1, 12));
                repeat (45) @(negedge clk);
            end
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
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
