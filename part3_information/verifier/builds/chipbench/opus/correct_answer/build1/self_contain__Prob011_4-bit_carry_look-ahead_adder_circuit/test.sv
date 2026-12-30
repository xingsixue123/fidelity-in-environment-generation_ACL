`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  [3:0] A_in;
    reg  [3:0] B_in;
    reg  C_1;
    wire [3:0] S_ref;
    wire [3:0] S_dut;
    wire CO_ref;
    wire CO_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_S = 0, errt_S = 0;
    reg en_S = 1'b1;     // per-output compare enable
    integer err_CO = 0, errt_CO = 0;
    reg en_CO = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable

    RefModule good1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule top_module1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    task check;
        reg bad, bad_alt;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_S && (S_ref !== (S_ref ^ S_dut ^ S_ref))) begin
                    if (err_S == 0) errt_S = $time;
                    err_S = err_S + 1; bad = 1'b1;
                end
                if (en_CO && (CO_ref !== (CO_ref ^ CO_dut ^ CO_ref))) begin
                    if (err_CO == 0) errt_CO = $time;
                    err_CO = err_CO + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    initial begin
        for (i = 0; i < 512; i = i + 1) begin {C_1, A_in, B_in} = i; #5 check(); #5; end
        for (i = 0; i < 500; i = i + 1) begin {C_1, A_in, B_in} = $random; #5 check(); #5; end
        $finish;
    end


    final begin
        if (err_S) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "S", err_S, errt_S);
        else $display("Hint: Output '%s' has no mismatches.", "S");
        if (err_CO) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "CO", err_CO, errt_CO);
        else $display("Hint: Output '%s' has no mismatches.", "CO");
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
