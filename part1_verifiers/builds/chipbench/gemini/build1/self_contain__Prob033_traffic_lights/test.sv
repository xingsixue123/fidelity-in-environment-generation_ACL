`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n, pass_request;
    logic [7:0] clock_ref, clock_dut;
    logic       red_ref, yellow_ref, green_ref;
    logic       red_dut, yellow_dut, green_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk          (clk),
        .rst_n        (rst_n),
        .pass_request (pass_request),
        .clock        (clock_ref),
        .red          (red_ref),
        .yellow       (yellow_ref),
        .green        (green_ref)
    );

    TopModule top_module1 (
        .clk          (clk),
        .rst_n        (rst_n),
        .pass_request (pass_request),
        .clock        (clock_dut),
        .red          (red_dut),
        .yellow       (yellow_dut),
        .green        (green_dut)
    );

    wire [10:0] ref_vec = {clock_ref, red_ref, yellow_ref, green_ref};
    wire [10:0] dut_vec = {clock_dut, red_dut, yellow_dut, green_dut};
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
                    $display("Mismatch at time %0t: rst_n=%b req=%b ref=(clk=%0d ryg=%b%b%b) dut=(clk=%0d ryg=%b%b%b)",
                             $time, rst_n, pass_request,
                             clock_ref, red_ref, yellow_ref, green_ref,
                             clock_dut, red_dut, yellow_dut, green_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n        = 1'b1;
        pass_request = 1'b0;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // 1. Full normal cycle: startup(2) + red(10) + green(60) + yellow(5) + red(10) = 87 cycles
        repeat (87) @(posedge clk);

        // 2. Now in GREEN (clock=60): wait 10 cycles (clock=50), pulse pass_request -> must jump to 10!
        repeat (10) @(posedge clk);
        pass_request <= 1'b1;
        @(posedge clk);
        pass_request <= 1'b0;
        // Wait 5 cycles (clock=5 <= 10), pulse pass_request again -> MUST NOT reset back to 10!
        repeat (5) @(posedge clk);
        pass_request <= 1'b1;
        @(posedge clk);
        pass_request <= 1'b0;
        // Wait through end of green + yellow (pulse pass_request during yellow -> ignored!)
        repeat (6) @(posedge clk);
        pass_request <= 1'b1; // during yellow
        @(posedge clk);
        pass_request <= 1'b0;
        // Wait into red (pulse pass_request during red -> ignored!)
        repeat (6) @(posedge clk);
        pass_request <= 1'b1; // during red
        @(posedge clk);
        pass_request <= 1'b0;
        repeat (12) @(posedge clk);

        // 3. Hold pass_request=1 continuously across green (must shorten to 10 once, then count down 10..1!)
        pass_request <= 1'b1;
        repeat (30) @(posedge clk);
        pass_request <= 1'b0;

        // 4. Mid-operation async reset (must immediately set lights=000 and clock=10!)
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // Verify post-reset startup (9, 8 off -> 10 red) and green boundary (clock==12 -> pass_request -> 10)
        repeat (60) @(posedge clk);
        pass_request <= 1'b1; // clock==12 (>10) -> shortens to 10!
        @(posedge clk);
        pass_request <= 1'b0;
        repeat (25) @(posedge clk);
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
