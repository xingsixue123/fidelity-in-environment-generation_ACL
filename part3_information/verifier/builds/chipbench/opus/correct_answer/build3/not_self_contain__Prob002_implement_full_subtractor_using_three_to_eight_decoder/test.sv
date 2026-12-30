`timescale 1 ps/1 ps

// Combinational full subtractor: all 8 input combinations repeatedly, in order and in random order.
module tb();
    logic A;
    logic B;
    logic Ci;
    wire D_ref, D_dut;
    wire Co_ref, Co_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule top_module1 (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    int errors = 0, samples = 0;
    int errc[2]; int errt[2];
    bit chk_en = 0;
    bit en_D = 1;
    bit en_Co = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_D && D_ref !== 'x && D_ref !== D_dut) note(0, bad);
            if (en_Co && Co_ref !== 'x && Co_ref !== Co_dut) note(1, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    initial begin : stimulus
        A = 0; B = 0; Ci = 0;
        @(negedge clk); chk_en = 1;
        repeat (4) for (int k = 0; k < 8; k++) begin {A, B, Ci} = k[2:0]; @(negedge clk); end
        repeat (200) begin {A, B, Ci} = $urandom; @(negedge clk); end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "D", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "D");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Co", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "Co");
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
