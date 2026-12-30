`timescale 1ps/1ps

module tb;
    reg  A;
    reg  B;
    reg  Ci;
    wire D_ref;
    wire Co_ref;
    wire D_dut;
    wire Co_dut;

    integer total_samples;
    integer mismatches;
    integer i;
    integer j;

    RefModule u_ref (
        .A  (A),
        .B  (B),
        .Ci (Ci),
        .D  (D_ref),
        .Co (Co_ref)
    );

    TopModule u_dut (
        .A  (A),
        .B  (B),
        .Ci (Ci),
        .D  (D_dut),
        .Co (Co_dut)
    );

    initial begin
        #100000;
        $display("TIMEOUT");
        $finish;
    end

    task automatic check;
        reg err;
        begin
            total_samples = total_samples + 1;
            err = 1'b0;
            if (D_ref  !== (D_ref  ^ D_dut  ^ D_ref))  err = 1'b1;
            if (Co_ref !== (Co_ref ^ Co_dut ^ Co_ref)) err = 1'b1;
            if (err) begin
                if (mismatches < 20)
                    $display("Mismatch at %0t: A=%b B=%b Ci=%b | ref={D=%b,Co=%b} dut={D=%b,Co=%b}",
                             $time, A, B, Ci, D_ref, Co_ref, D_dut, Co_dut);
                mismatches = mismatches + 1;
            end
        end
    endtask

    initial begin
        total_samples = 0;
        mismatches    = 0;

        // Exhaustive check of all 8 input combinations
        for (i = 0; i < 8; i = i + 1) begin
            {A, B, Ci} = i[2:0];
            #5;
            check();
        end

        // Exhaustive check of all 8x8 input transitions
        for (i = 0; i < 8; i = i + 1) begin
            for (j = 0; j < 8; j = j + 1) begin
                {A, B, Ci} = i[2:0];
                #5;
                check();
                {A, B, Ci} = j[2:0];
                #5;
                check();
            end
        end

        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", mismatches, total_samples);
    end
endmodule
