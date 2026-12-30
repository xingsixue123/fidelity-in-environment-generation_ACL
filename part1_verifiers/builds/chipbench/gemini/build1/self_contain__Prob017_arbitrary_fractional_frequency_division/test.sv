`timescale 1 ps/1 ps

module tb();
    logic clk_in = 0;
    logic rst;
    logic clk_out_ref, clk_out_dut;

    always #5 clk_in = ~clk_in;

    RefModule good1 (
        .clk_in  (clk_in),
        .rst     (rst),
        .clk_out (clk_out_ref)
    );

    TopModule top_module1 (
        .clk_in  (clk_in),
        .rst     (rst),
        .clk_out (clk_out_dut)
    );

    wire tb_match = (clk_out_ref === (clk_out_ref ^ clk_out_dut ^ clk_out_ref));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk_in, negedge clk_in) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 15)
                    $display("Mismatch at time %0t: rst=%b ref=%b dut=%b", $time, rst, clk_out_ref, clk_out_dut);
                errors++;
            end
        end
    end

    initial begin
        rst = 1'b1;
        #1;
        rst = 1'b0;
        repeat (2) @(posedge clk_in);
        check_en <= 1'b1;
        @(negedge clk_in);
        rst = 1'b1;

        // Run 3 full 87-cycle macro-frames (261 cycles)
        repeat (261) @(posedge clk_in);

        // Mid-frame reset during odd section (verify clean restart)
        repeat (30) @(posedge clk_in);
        check_en = 1'b0;
        @(negedge clk_in);
        rst = 1'b0;
        repeat (2) @(posedge clk_in);
        check_en = 1'b1;
        @(negedge clk_in);
        rst = 1'b1;

        // Run 2 more macro-frames (174 cycles)
        repeat (174) @(posedge clk_in);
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
