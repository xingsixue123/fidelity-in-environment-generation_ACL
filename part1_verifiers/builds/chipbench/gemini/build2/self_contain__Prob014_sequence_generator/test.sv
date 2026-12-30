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

    logic rst_n;
    wire  data_ref, data_dut;

    RefModule good1 (
        .clk   (clk),
        .rst_n (rst_n),
        .data  (data_ref)
    );

    TopModule top_module1 (
        .clk   (clk),
        .rst_n (rst_n),
        .data  (data_dut)
    );

    wire tb_match = (data_ref === (data_ref ^ data_dut ^ data_ref));

    initial begin
        rst_n = 1'b0;
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // Run 5 full cycles of 001011 (30 cycles)
        repeat (30) @(posedge clk);

        // Advance to a cycle where data == 1 (edge 3 outputs 1) and assert async reset mid-cycle!
        repeat (3) @(posedge clk);
        @(negedge clk);
        rst_n <= 1'b0; // data MUST immediately go 0 asynchronously!
        @(posedge clk);
        rst_n <= 1'b1;

        // Run 4 more full cycles after async reset
        repeat (24) @(posedge clk);

        // Reset at another phase (after 5 cycles -> data == 1)
        repeat (5) @(posedge clk);
        @(negedge clk);
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;
        repeat (18) @(posedge clk);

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
