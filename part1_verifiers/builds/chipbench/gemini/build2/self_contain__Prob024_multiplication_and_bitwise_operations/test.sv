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

    logic [7:0]  A;
    wire  [15:0] B_ref, B_dut;

    RefModule good1 (
        .A (A),
        .B (B_ref)
    );

    TopModule top_module1 (
        .A (A),
        .B (B_dut)
    );

    wire tb_match = (B_ref === (B_ref ^ B_dut ^ B_ref));

    integer i;

    initial begin
        A = 8'd0;

        // Exhaustively test all 256 possible values of A (0..255)
        for (i = 0; i < 256; i = i + 1) begin
            @(posedge clk);
            A <= i[7:0];
        end

        // Also test reverse order transitions
        for (i = 255; i >= 0; i = i - 1) begin
            @(posedge clk);
            A <= i[7:0];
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
