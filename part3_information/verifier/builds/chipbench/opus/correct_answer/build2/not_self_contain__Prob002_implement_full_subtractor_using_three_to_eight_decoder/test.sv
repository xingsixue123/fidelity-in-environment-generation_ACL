`timescale 1 ps/1 ps

// Combinational full subtractor: all 8 input combinations, applied as every ordered pair
// (from -> to) of combinations so that all 64 transitions are exercised; outputs compared 5 ps
// after each change.
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic A, B, Ci;
    wire  D_ref, Co_ref, D_dut, Co_dut;

    RefModule good1 (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule top_module1 (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_D = 0, errt_D = 0, err_Co = 0, errt_Co = 0;

    task automatic check();
        bit bd, bc;
        bd = (D_ref !== D_dut);
        bc = (Co_ref !== Co_dut);
        samples++;
        if (bd | bc) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (bd) begin if (err_D == 0) errt_D = $time; err_D++; end
        if (bc) begin if (err_Co == 0) errt_Co = $time; err_Co++; end
    endtask

    task automatic apply(input [2:0] v);
        {A, B, Ci} = v;
        #5 check();
        #5;
    endtask

    initial begin
        #1;
        for (int i = 0; i < 8; i++)
            for (int j = 0; j < 8; j++) begin
                apply(i[2:0]);
                apply(j[2:0]);
            end
        for (int i = 7; i >= 0; i--) apply(i[2:0]);
        #1 $finish;
    end

    final begin
        if (err_D) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "D", err_D, errt_D);
        else $display("Hint: Output '%s' has no mismatches.", "D");
        if (err_Co) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Co", err_Co, errt_Co);
        else $display("Hint: Output '%s' has no mismatches.", "Co");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
