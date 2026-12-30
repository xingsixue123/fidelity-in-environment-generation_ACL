`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n;
    logic [3:0] Q_ref, Q_dut;

    always #5 clk = ~clk;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 15)
                    $display("Mismatch at time %0t: rst_n=%b ref=%b dut=%b", $time, rst_n, Q_ref, Q_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n = 1'b1;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // Run 5 full 8-state cycles (40 clocks)
        repeat (40) @(posedge clk);

        // Mid-cycle async reset while Q == 4'b1111 (at 4th clock)
        repeat (4) @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // Run 3 more full cycles (24 clocks)
        repeat (24) @(posedge clk);
        #4;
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
