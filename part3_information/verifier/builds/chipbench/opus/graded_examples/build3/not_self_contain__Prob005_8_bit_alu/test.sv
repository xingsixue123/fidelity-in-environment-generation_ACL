`timescale 1 ps/1 ps
`default_nettype wire

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_out_c = 0, errortime_out_c = 0;
    int shown = 0;

    logic [7:0] in_A, in_B;
    logic [1:0] in_operation;
    wire  [7:0] out_c_ref, out_c_dut;

    RefModule good1 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
    TopModule top_module1 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));

    task automatic check();
        samples++;
        if (out_c_ref !== (out_c_ref ^ out_c_dut ^ out_c_ref)) begin
            if (errors_out_c == 0) errortime_out_c = $time;
            errors_out_c++;
            if (errors == 0) errortime = $time;
            errors++;
            if (shown < 10) begin
                shown++;
                $display("Mismatch at %0t: in_operation=%b in_A=%h in_B=%h  ref=%h dut=%h",
                         $time, in_operation, in_A, in_B, out_c_ref, out_c_dut);
            end
        end
    endtask

    // apply a vector, compare 5 time units later (inputs settled), next vector 10 units later
    task automatic apply(input logic [1:0] op, input logic [7:0] a, input logic [7:0] b);
        in_operation = op; in_A = a; in_B = b;
        #5 check();
        #5;
    endtask

    initial begin
        in_A = 0; in_B = 0; in_operation = 0;
        #10;
        // exhaustive: every operation with every operand pair (2^18 vectors)
        for (int op = 0; op < 4; op++)
            for (int a = 0; a < 256; a++)
                for (int b = 0; b < 256; b++)
                    apply(op[1:0], a[7:0], b[7:0]);
        // random operation changes with fixed / random operands
        repeat (4000) apply($urandom, $urandom, $urandom);
        #1 $finish;
    end

    final begin
        if (errors_out_c) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out_c", errors_out_c, errortime_out_c);
        else $display("Hint: Output '%s' has no mismatches.", "out_c");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #100000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
