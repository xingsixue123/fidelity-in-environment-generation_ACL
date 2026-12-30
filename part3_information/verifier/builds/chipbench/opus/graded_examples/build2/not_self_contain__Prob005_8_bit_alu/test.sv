`timescale 1 ps/1 ps

// 8-bit ALU (combinational): exhaustive test of all 2^18 combinations of
// in_operation, in_A and in_B, then random fast-changing vectors; out_c is
// compared 1 time unit after each change (zero-delay logic expected).
module tb();

    logic [7:0] in_A, in_B;
    logic [1:0] in_operation;
    wire  [7:0] out_c_ref, out_c_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
    TopModule top_module1 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));

    task automatic check();
        samples++;
        if (out_c_ref !== (out_c_ref ^ out_c_dut ^ out_c_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    initial begin
        // examples of the prompt
        in_A = 8'b10101100; in_B = 8'b00111010;
        for (int op = 0; op < 4; op++) begin in_operation = op; #1 check(); #1; end
        // exhaustive, operation in the inner loop so that it toggles a lot
        for (int ab = 0; ab < 65536; ab++)
            for (int op = 0; op < 4; op++) begin
                {in_A, in_B} = ab[15:0];
                in_operation = op[1:0];
                #1 check();
                #1;
            end
        repeat (5000) begin
            {in_A, in_B, in_operation} = $urandom;
            #1 check();
            #1;
        end
        #10 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out_c", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "out_c");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
