`timescale 1 ps/1 ps
`default_nettype wire

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_B = 0, errortime_B = 0;
    int shown = 0;

    logic [7:0]  A;
    wire  [15:0] B_ref, B_dut;

    RefModule good1 (.A(A), .B(B_ref));
    TopModule top_module1 (.A(A), .B(B_dut));

    task automatic check();
        samples++;
        if (B_ref !== (B_ref ^ B_dut ^ B_ref)) begin
            if (errors_B == 0) errortime_B = $time;
            errors_B++;
            if (errors == 0) errortime = $time;
            errors++;
            if (shown < 10) begin
                shown++;
                $display("Mismatch at %0t: A=%h (%0d)  ref B=%h (%0d)  dut B=%h", $time, A, A, B_ref, B_ref, B_dut);
            end
        end
    endtask

    // apply a vector, compare 5 time units later (inputs settled), next vector 10 units later
    task automatic apply(input logic [7:0] a);
        A = a;
        #5 check();
        #5;
    endtask

    initial begin
        A = 8'd0;
        #10;
        // exhaustive, ascending and descending
        for (int a = 0; a < 256; a++) apply(a[7:0]);
        for (int a = 255; a >= 0; a--) apply(a[7:0]);
        // corner values and random
        apply(8'h00); apply(8'hFF); apply(8'h80); apply(8'h7F); apply(8'h01); apply(8'hFE);
        repeat (300) apply($urandom);
        #1 $finish;
    end

    final begin
        if (errors_B) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "B", errors_B, errortime_B);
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
