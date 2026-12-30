`timescale 1 ps/1 ps

module tb();
    logic clk_in = 0;
    logic rst;
    logic clk_out7_ref, clk_out7_dut;

    always #5 clk_in = ~clk_in;

    RefModule good1 (
        .clk_in   (clk_in),
        .rst      (rst),
        .clk_out7 (clk_out7_ref)
    );

    TopModule top_module1 (
        .clk_in   (clk_in),
        .rst      (rst),
        .clk_out7 (clk_out7_dut)
    );

    wire tb_match = (clk_out7_ref === (clk_out7_ref ^ clk_out7_dut ^ clk_out7_ref));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    // Sample every half-cycle (both posedge+4 and negedge+4) to verify exact 3.5-cycle 50% duty cycle
    always @(posedge clk_in, negedge clk_in) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 15)
                    $display("Mismatch at time %0t: rst=%b clk_in=%b ref=%b dut=%b",
                             $time, rst, clk_in, clk_out7_ref, clk_out7_dut);
                errors++;
            end
        end
    end

    initial begin
        rst = 1'b1;
        #1;
        rst = 1'b0;
        // Hold reset across a full cycle (posedge + negedge) so both sync and async resets initialize cleanly
        @(posedge clk_in);
        @(negedge clk_in);
        #2;
        check_en = 1'b1;
        rst = 1'b1;

        // Run 10 full divided periods (70 input clock cycles)
        repeat (70) @(posedge clk_in);

        // Mid-run reset (mask during reset assertion so sync/async both pass, release away from both edges)
        repeat (4) @(posedge clk_in);
        check_en = 1'b0;
        @(negedge clk_in); #2;
        rst = 1'b0;
        @(posedge clk_in);
        @(negedge clk_in); #2;
        check_en = 1'b1;
        rst = 1'b1;

        // Run 5 more full divided periods (35 input clock cycles)
        repeat (35) @(posedge clk_in);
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
