`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n;
    logic [5:0] second_ref, minute_ref;
    logic [5:0] second_dut, minute_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .second (second_ref),
        .minute (minute_ref)
    );

    TopModule top_module1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .second (second_dut),
        .minute (minute_dut)
    );

    wire [11:0] ref_vec = {minute_ref, second_ref};
    wire [11:0] dut_vec = {minute_dut, second_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 15)
                    $display("Mismatch at time %0t: rst_n=%b ref=(m=%0d s=%0d) dut=(m=%0d s=%0d)",
                             $time, rst_n, minute_ref, second_ref, minute_dut, second_dut);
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

        // Run past full 60 minutes (60 * 60 + 30 = 3630 cycles) to verify 60->1 wrap AND pause at minute==60
        repeat (3630) @(posedge clk);

        // Async reset from paused state (must immediately reset both counters to 0)
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // Run 130 cycles (2+ minutes) after reset
        repeat (130) @(posedge clk);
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
