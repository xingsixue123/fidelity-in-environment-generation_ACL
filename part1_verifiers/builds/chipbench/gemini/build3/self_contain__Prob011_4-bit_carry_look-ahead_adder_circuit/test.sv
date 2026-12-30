`timescale 1ps/1ps

module tb;

    reg [3:0] A_in;
    reg [3:0] B_in;
    reg       C_1;

    wire [3:0] S_ref,  S_dut;
    wire       CO_ref, CO_dut;

    RefModule u_ref (
        .A_in (A_in),
        .B_in (B_in),
        .C_1  (C_1),
        .S    (S_ref),
        .CO   (CO_ref)
    );

    TopModule u_dut (
        .A_in (A_in),
        .B_in (B_in),
        .C_1  (C_1),
        .S    (S_dut),
        .CO   (CO_dut)
    );

    int errors = 0;
    int samples = 0;

    wire [4:0] ref_vec = {CO_ref, S_ref};
    wire [4:0] dut_vec = {CO_dut, S_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    integer i;

    initial begin
        // Exhaustively test all 512 combinations of {A_in, B_in, C_1}
        for (i = 0; i < 512; i = i + 1) begin
            A_in = i[8:5];
            B_in = i[4:1];
            C_1  = i[0];
            #10;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: A_in=%b B_in=%b C_1=%b | ref=(CO=%b,S=%b) dut=(CO=%b,S=%b)",
                             $time, A_in, B_in, C_1, CO_ref, S_ref, CO_dut, S_dut);
                errors++;
            end
        end

        #10 $finish;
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
