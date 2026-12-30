`timescale 1 ps/1 ps

module tb();
    logic [3:0] A_in, B_in;
    logic       C_1;
    logic [3:0] S_ref, S_dut;
    logic       CO_ref, CO_dut;

    RefModule good1 (
        .A_in (A_in),
        .B_in (B_in),
        .C_1  (C_1),
        .S    (S_ref),
        .CO   (CO_ref)
    );

    TopModule top_module1 (
        .A_in (A_in),
        .B_in (B_in),
        .C_1  (C_1),
        .S    (S_dut),
        .CO   (CO_dut)
    );

    wire [4:0] ref_vec = {CO_ref, S_ref};
    wire [4:0] dut_vec = {CO_dut, S_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    int errors = 0;
    int samples = 0;

    initial begin
        int v;
        // Exhaustively test all 2^9 = 512 combinations of {A_in, B_in, C_1}
        for (v = 0; v < 512; v++) begin
            {A_in, B_in, C_1} = v[8:0];
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: A=%h B=%h Cin=%b ref=(CO=%b S=%h) dut=(CO=%b S=%h)",
                             $time, A_in, B_in, C_1, CO_ref, S_ref, CO_dut, S_dut);
                errors++;
            end
            #5;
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
