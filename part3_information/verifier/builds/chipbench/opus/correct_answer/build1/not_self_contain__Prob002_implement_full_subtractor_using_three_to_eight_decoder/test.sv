`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  A;
    reg  B;
    reg  Ci;
    wire D_ref;
    wire D_dut;
    wire Co_ref;
    wire Co_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_D = 0, errt_D = 0;
    reg en_D = 1'b1;     // per-output compare enable
    integer err_Co = 0, errt_Co = 0;
    reg en_Co = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable

    RefModule good1 (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule top_module1 (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_D && (D_ref !== (D_ref ^ D_dut ^ D_ref))) begin
                    if (err_D == 0) errt_D = $time;
                    err_D = err_D + 1; bad = 1'b1;
                end
                if (en_Co && (Co_ref !== (Co_ref ^ Co_dut ^ Co_ref))) begin
                    if (err_Co == 0) errt_Co = $time;
                    err_Co = err_Co + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    initial begin
        for (i = 0; i < 8; i = i + 1) begin {A, B, Ci} = i; #5 check(); #5; end
        for (i = 0; i < 200; i = i + 1) begin {A, B, Ci} = $random; #5 check(); #5; end
        $finish;
    end


    final begin
        if (err_D) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "D", err_D, errt_D);
        else $display("Hint: Output '%s' has no mismatches.", "D");
        if (err_Co) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Co", err_Co, errt_Co);
        else $display("Hint: Output '%s' has no mismatches.", "Co");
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
