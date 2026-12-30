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

    logic [1:0] d0, d1, d2, d3, sel;
    wire  [1:0] mux_out_ref, mux_out_dut;

    RefModule good1 (
        .d0      (d0),
        .d1      (d1),
        .d2      (d2),
        .d3      (d3),
        .sel     (sel),
        .mux_out (mux_out_ref)
    );

    TopModule top_module1 (
        .d0      (d0),
        .d1      (d1),
        .d2      (d2),
        .d3      (d3),
        .sel     (sel),
        .mux_out (mux_out_dut)
    );

    wire tb_match = (mux_out_ref === (mux_out_ref ^ mux_out_dut ^ mux_out_ref));

    integer i;

    initial begin
        // Start with the example values from prompt
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00; sel = 2'b00;
        for (i = 0; i < 4; i = i + 1) begin
            @(posedge clk);
            sel <= i[1:0];
        end

        // Exhaustive sweep of all 1024 possible input combinations
        for (i = 0; i < 1024; i = i + 1) begin
            @(posedge clk);
            {sel, d3, d2, d1, d0} <= i[9:0];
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
