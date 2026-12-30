`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [3:0] A_in, B_in;
    logic       C_1;

    wire [3:0] S_ref, S_dut;
    wire       CO_ref, CO_dut;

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

    integer i;

    initial begin
        A_in = 4'd0; B_in = 4'd0; C_1 = 1'b0;

        // Exhaustive sweep over all 512 input combinations
        for (i = 0; i < 512; i = i + 1) begin
            @(posedge clk);
            {C_1, A_in, B_in} <= i[8:0];
        end

        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
