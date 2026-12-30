`timescale 1 ps/1 ps

// Combinational constant multiplier B = A * 0xFB (unsigned, 16 bits).
// Exhaustive: all 256 values of A (ascending, then descending, then random
// fast changes); B compared 4 time units after every change, exact match.
module tb();

    int errors = 0;
    int errortime = 0;
    int samples = 0;

    logic [7:0]  A;
    wire  [15:0] B_ref, B_dut;

    RefModule good1 (.A(A), .B(B_ref));
    TopModule top_module1 (.A(A), .B(B_dut));

    task automatic check;
        samples++;
        if (B_ref !== (B_ref ^ B_dut ^ B_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    initial begin
        for (int v = 0; v < 256; v++) begin
            A = v[7:0];
            #4 check();
            #6;
        end
        for (int v = 255; v >= 0; v--) begin
            A = v[7:0];
            #4 check();
            #6;
        end
        repeat (300) begin
            A = $urandom;
            #4 check();
            #1;
        end
        #10 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "B", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "B");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
