`timescale 1 ps/1 ps

// Combinational 8-bit ALU: exhaustive over all 2^18 (in_operation, in_A, in_B) combinations,
// followed by 2000 random vectors; outputs compared 5 ps after each change.
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [7:0] in_A, in_B;
    logic [1:0] in_operation;
    wire  [7:0] out_c_ref, out_c_dut;

    RefModule good1 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
    TopModule top_module1 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_op[4];
    integer seed = 12345;

    task automatic check();
        samples++;
        if (out_c_ref !== out_c_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            err_op[in_operation]++;
        end
    endtask

    initial begin
        for (int k = 0; k < 4; k++) err_op[k] = 0;
        #1;
        for (int i = 0; i < (1 << 18); i++) begin
            {in_operation, in_A, in_B} = i[17:0];
            #5 check();
            #5;
        end
        repeat (2000) begin
            {in_operation, in_A, in_B} = $random(seed);
            #5 check();
            #5;
        end
        #1 $finish;
    end

    int fk;
    final begin
        for (fk = 0; fk < 4; fk++)
            if (err_op[fk]) $display("Hint: Output '%s' has %0d mismatches for in_operation=%b.", "out_c", err_op[fk], fk[1:0]);
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out_c", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "out_c");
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
