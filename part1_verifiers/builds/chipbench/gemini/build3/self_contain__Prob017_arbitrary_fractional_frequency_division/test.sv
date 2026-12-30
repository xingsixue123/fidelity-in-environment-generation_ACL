`timescale 1ps/1ps

module tb;

    reg clk_in = 1'b0;
    always #5 clk_in = ~clk_in;

    logic rst;
    wire  clk_out_ref, clk_out_dut;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (clk_out_ref === (clk_out_ref ^ clk_out_dut ^ clk_out_ref));

    always @(posedge clk_in or negedge clk_in) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst=%b | ref=%b dut=%b",
                             $time, rst, clk_out_ref, clk_out_dut);
                errors++;
            end
        end
    end

    task automatic apply_reset;
        begin
            // Mask checks across assertion so both sync and async reset settle identically
            check_en = 1'b0;
            rst <= 1'b0;
            @(posedge clk_in);
            @(negedge clk_in);
            check_en = 1'b1;
            @(posedge clk_in);
            rst <= 1'b1;
        end
    endtask

    initial begin
        rst = 1'b0;
        check_en = 1'b0;

        // Initial reset across full clock cycle
        @(posedge clk_in);
        @(negedge clk_in);
        check_en = 1'b1;
        @(posedge clk_in);
        rst <= 1'b1;

        // Run > 3 full 87-cycle super-periods (270 cycles)
        repeat (270) @(posedge clk_in);

        // Mid-run reset during even period while clk_out is high
        apply_reset();
        repeat (30) @(posedge clk_in);

        // Mid-run reset during odd period (past cyc_cnt=24)
        apply_reset();
        repeat (100) @(posedge clk_in);

        @(posedge clk_in);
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
