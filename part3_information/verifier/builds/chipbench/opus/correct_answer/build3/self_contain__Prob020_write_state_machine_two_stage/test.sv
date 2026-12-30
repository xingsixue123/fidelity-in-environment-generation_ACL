`timescale 1 ps/1 ps

// Moore FSM: random data with long runs of 1s and 0s (every transition of the table), asynchronous resets
// asserted/released between clock edges, also while in S4 (flag must drop at once).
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

    task automatic async_reset(input int cycles);
        #2 rst = 0;
        repeat (cycles) @(negedge clk);
        #($urandom_range(0, 1) ? $urandom_range(1, 3) : $urandom_range(6, 8)) rst = 1;
    endtask

    initial begin : stimulus
        rst = 0; data = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst = 1;
        repeat (3000) begin
            case ($urandom_range(0, 9))
                0, 1: begin data = 1; repeat ($urandom_range(1, 6)) @(negedge clk); end
                2: begin data = 0; repeat ($urandom_range(1, 4)) @(negedge clk); end
                3: if ($urandom_range(0, 5) == 0) async_reset($urandom_range(0, 2));
                default: begin data = $urandom; @(negedge clk); end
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
