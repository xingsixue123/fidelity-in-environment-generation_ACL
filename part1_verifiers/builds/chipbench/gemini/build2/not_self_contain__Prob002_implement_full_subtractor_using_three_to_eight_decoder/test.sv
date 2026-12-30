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

    logic A, B, Ci;

    wire D_ref, Co_ref;
    wire D_dut, Co_dut;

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

    integer i, j;

    initial begin
        {A, B, Ci} = 3'b000;

        // Exhaustively test all 8 inputs and all 64 pairwise transitions
        for (i = 0; i < 8; i = i + 1) begin
            for (j = 0; j < 8; j = j + 1) begin
                @(posedge clk); {A, B, Ci} <= i[2:0];
                @(posedge clk); {A, B, Ci} <= j[2:0];
            end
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
