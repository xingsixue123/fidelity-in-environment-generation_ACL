`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (Q_ref === (Q_ref ^ Q_dut ^ Q_ref));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b | ref=%b dut=%b",
                             $time, rst_n, Q_ref, Q_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // Run 5 full 8-state cycles (40 cycles)
        repeat (40) @(posedge clk);

        // Advance 4 cycles to Q == 4'b1111, then assert async rst_n=0 at negedge clk
        repeat (4) @(posedge clk);
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Advance 5 cycles to Q == 4'b0111, then assert async rst_n=0 at negedge clk
        repeat (5) @(posedge clk);
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Run 3 more full 8-state cycles (24 cycles)
        repeat (24) @(posedge clk);

        @(posedge clk);
        #2 $finish;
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
