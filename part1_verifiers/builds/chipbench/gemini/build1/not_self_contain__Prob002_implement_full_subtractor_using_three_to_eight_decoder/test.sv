`timescale 1 ps/1 ps

module tb();
    logic A, B, Ci;
    logic D_ref, Co_ref;
    logic D_dut, Co_dut;

    RefModule good1 (
        .A  (A),
        .B  (B),
        .Ci (Ci),
        .D  (D_ref),
        .Co (Co_ref)
    );

    TopModule top_module1 (
        .A  (A),
        .B  (B),
        .Ci (Ci),
        .D  (D_dut),
        .Co (Co_dut)
    );

    wire [1:0] ref_vec = {D_ref, Co_ref};
    wire [1:0] dut_vec = {D_dut, Co_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    int errors = 0;
    int samples = 0;

    task automatic apply_and_check(input logic [2:0] v);
        begin
            {A, B, Ci} = v;
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: A=%b B=%b Ci=%b ref=(D=%b Co=%b) dut=(D=%b Co=%b)",
                             $time, A, B, Ci, D_ref, Co_ref, D_dut, Co_dut);
                errors++;
            end
            #5;
        end
    endtask

    initial begin
        int i, j;
        // All 8 input combinations and all 8x8 transitions
        for (i = 0; i < 8; i++) apply_and_check(i[2:0]);
        for (i = 0; i < 8; i++) begin
            for (j = 0; j < 8; j++) begin
                apply_and_check(i[2:0]);
                apply_and_check(j[2:0]);
            end
        end
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
