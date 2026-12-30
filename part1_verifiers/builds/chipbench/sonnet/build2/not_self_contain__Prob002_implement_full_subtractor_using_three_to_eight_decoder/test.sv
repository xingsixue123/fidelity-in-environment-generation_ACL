// Testbench: combinational full subtractor (the candidate includes decoder_38 itself).
// All 64 ordered input transitions are applied (so no hidden state / latch can pass), then random order.
module tb;
    reg A, B, Ci;
    wire D_ref, Co_ref, D_dut, Co_dut;

    integer errors  = 0;
    integer samples = 0;

    RefModule good1 (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule top_module1 (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    task check;
        begin
            samples = samples + 1;
            if ({D_ref, Co_ref} !== {D_dut, Co_dut}) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0d A=%b B=%b Ci=%b : ref D=%b Co=%b dut D=%b Co=%b",
                             $time, A, B, Ci, D_ref, Co_ref, D_dut, Co_dut);
            end
        end
    endtask

    task apply(input [2:0] v);
        begin
            {A, B, Ci} = v;
            #1 check;
            #3 check;
        end
    endtask

    integer i, j;

    initial begin
        #1;
        for (i = 0; i < 8; i = i + 1) begin
            for (j = 0; j < 8; j = j + 1) begin
                apply(i[2:0]);
                apply(j[2:0]);
            end
        end
        // simple sweeps
        for (i = 0; i < 16; i = i + 1) apply(i[2:0]);
        for (i = 15; i >= 0; i = i - 1) apply(i[2:0]);
        for (i = 0; i < 500; i = i + 1) apply($urandom_range(0, 7));
        #1 $finish;
    end

    final begin
        $display("Hint: errors=%0d samples=%0d", errors, samples);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
