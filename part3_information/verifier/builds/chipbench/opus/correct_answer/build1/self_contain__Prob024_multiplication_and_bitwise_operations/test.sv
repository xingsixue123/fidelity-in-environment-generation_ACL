`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  [7:0] A;
    wire [15:0] B_ref;
    wire [15:0] B_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_B = 0, errt_B = 0;
    reg en_B = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable

    RefModule good1 (.A(A), .B(B_ref));
    TopModule top_module1 (.A(A), .B(B_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_B && (B_ref !== (B_ref ^ B_dut ^ B_ref))) begin
                    if (err_B == 0) errt_B = $time;
                    err_B = err_B + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    initial begin
        for (i = 0; i < 256; i = i + 1) begin A = i; #5 check(); #5; end
        for (i = 0; i < 256; i = i + 1) begin A = $random; #5 check(); #5; end
        $finish;
    end


    final begin
        if (err_B) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "B", err_B, errt_B);
        else $display("Hint: Output '%s' has no mismatches.", "B");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
