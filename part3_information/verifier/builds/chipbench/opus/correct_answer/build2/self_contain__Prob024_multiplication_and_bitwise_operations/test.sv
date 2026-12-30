`timescale 1 ps/1 ps

// Combinational unsigned multiply by 0xFB: exhaustive over all 256 values of A.
module tb();
    logic [7:0]  A;
    wire  [15:0] B_ref, B_dut;

    RefModule good1 (.A(A), .B(B_ref));
    TopModule top_module1 (.A(A), .B(B_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_B = 0, errt_B = 0;

    task automatic check();
        samples++;
        if (B_ref !== B_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_B == 0) errt_B = $time;
            err_B++;
        end
    endtask

    initial begin
        for (int i = 0; i < 256; i++) begin
            A = i[7:0];
            #5; check(); #5;
        end
        // a second pass in descending order (catches any order dependence)
        for (int i = 255; i >= 0; i--) begin
            A = i[7:0];
            #5; check(); #5;
        end
        #1 $finish;
    end

    final begin
        if (err_B) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "B", err_B, errt_B);
        else $display("Hint: Output '%s' has no mismatches.", "B");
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
