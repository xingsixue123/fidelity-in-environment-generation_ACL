`timescale 1 ps/1 ps

// Combinational 4-bit adder: all 512 input combinations, twice (in order and random order).
module tb();
    logic [3:0] A_in;
    logic [3:0] B_in;
    logic C_1;
    wire [3:0] S_ref, S_dut;
    wire CO_ref, CO_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule top_module1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    int errors = 0, samples = 0;
    int errc[2]; int errt[2];
    bit chk_en = 0;
    bit en_S = 1;
    bit en_CO = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_S && S_ref !== 'x && S_ref !== S_dut) note(0, bad);
            if (en_CO && CO_ref !== 'x && CO_ref !== CO_dut) note(1, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    initial begin : stimulus
        A_in = 0; B_in = 0; C_1 = 0;
        @(negedge clk); chk_en = 1;
        for (int k = 0; k < 512; k++) begin {A_in, B_in, C_1} = k[8:0]; @(negedge clk); end
        repeat (512) begin {A_in, B_in, C_1} = $urandom; @(negedge clk); end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "S", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "S");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "CO", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "CO");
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
