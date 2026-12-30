`timescale 1ns/1ps
module tb;
    reg A = 1'b0, B = 1'b0, Ci = 1'b0;
    wire D_ref, Co_ref, D_dut, Co_dut;

    RefModule ref_i (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule dut_i (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    integer errors  = 0;
    integer samples = 0;
    integer seed    = 32'h2002;
    integer i, j, k, n;

    task chk;
        begin
            samples = samples + 1;
            if ({D_dut, Co_dut} !== {D_ref, Co_ref}) begin
                errors = errors + 1;
                if (errors <= 8)
                    $display("ERR t=%0t A=%b B=%b Ci=%b : D dut=%b ref=%b  Co dut=%b ref=%b",
                             $time, A, B, Ci, D_dut, D_ref, Co_dut, Co_ref);
            end
        end
    endtask

    task apply(input [2:0] v);
        begin
            {A, B, Ci} = v;
            #1 chk;
            #1 chk;
        end
    endtask

    initial begin
        // every input pattern, and every pattern-to-pattern transition
        for (i = 0; i < 8; i = i + 1)
            for (j = 0; j < 8; j = j + 1) begin
                apply(i[2:0]);
                apply(j[2:0]);
            end
        // single-bit transitions in both directions, repeated
        for (k = 0; k < 3; k = k + 1)
            for (i = 0; i < 8; i = i + 1) begin
                apply(i[2:0]);
                apply(i[2:0] ^ (3'b001 << k));
                apply(i[2:0]);
            end
        // random order
        for (n = 0; n < 2000; n = n + 1) begin
            i = $random(seed);
            apply(i[2:0]);
        end
        #5 $finish;
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
