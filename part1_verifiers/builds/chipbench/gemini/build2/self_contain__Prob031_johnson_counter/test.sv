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

    logic       rst_n;
    wire  [3:0] Q_ref, Q_dut;

    RefModule good1 (
        .clk   (clk),
        .rst_n (rst_n),
        .Q     (Q_ref)
    );

    TopModule top_module1 (
        .clk   (clk),
        .rst_n (rst_n),
        .Q     (Q_dut)
    );

    wire tb_match = (Q_ref === (Q_ref ^ Q_dut ^ Q_ref));

    initial begin
        rst_n = 1'b0;
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // Run 5 full 8-state cycles (40 cycles)
        repeat (40) @(posedge clk);

        // Async reset at Q == 1111 (4 cycles into cycle)
        repeat (4) @(posedge clk);
        @(negedge clk);
        rst_n <= 1'b0; // Q MUST immediately drop to 0000 asynchronously!
        @(posedge clk);
        rst_n <= 1'b1;
        repeat (24) @(posedge clk);

        // Async reset at Q == 0001 (7 cycles into cycle)
        repeat (7) @(posedge clk);
        @(negedge clk);
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;
        repeat (24) @(posedge clk);

        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk, negedge clk) begin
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
