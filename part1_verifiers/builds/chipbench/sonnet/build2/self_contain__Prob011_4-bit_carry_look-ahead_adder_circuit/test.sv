module tb;
    reg  [3:0] A_in;
    reg  [3:0] B_in;
    reg        C_1;
    wire [3:0] S_ref, S_dut;
    wire       CO_ref, CO_dut;

    integer errors = 0;
    integer samples = 0;
    integer shown = 0;
    integer i;

    RefModule good1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule top_module1 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if ({S_ref, CO_ref} !== {S_dut, CO_dut}) begin
                errors = errors + 1;
                if (shown < 10) begin
                    shown = shown + 1;
                    $display("MISMATCH t=%0t A=%b B=%b C_1=%b : ref S=%b CO=%b dut S=%b CO=%b",
                             $time, A_in, B_in, C_1, S_ref, CO_ref, S_dut, CO_dut);
                end
            end
        end
    endtask

    initial begin
        A_in = 0; B_in = 0; C_1 = 0;
        #1;
        // exhaustive, two passes (ascending, then gray-ish/descending order so every
        // transition type between vectors is exercised) with checks right after the change
        // and again later in the time step window
        for (i = 0; i < 512; i = i + 1) begin
            {C_1, A_in, B_in} = i[8:0];
            #1 check;
            #3 check;
        end
        for (i = 511; i >= 0; i = i - 1) begin
            {C_1, A_in, B_in} = i[8:0] ^ (i[8:0] >> 1);
            #1 check;
            #3 check;
        end
        // random order
        for (i = 0; i < 1000; i = i + 1) begin
            {C_1, A_in, B_in} = $urandom;
            #1 check;
            #2 check;
        end
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
