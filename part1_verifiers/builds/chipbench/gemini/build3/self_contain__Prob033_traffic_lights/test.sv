`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    logic       rst_n;
    logic       pass_request;
    wire  [7:0] clock_ref, clock_dut;
    wire        red_ref, red_dut;
    wire        yellow_ref, yellow_dut;
    wire        green_ref, green_dut;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [10:0] ref_vec = {clock_ref, red_ref, yellow_ref, green_ref};
    wire [10:0] dut_vec = {clock_dut, red_dut, yellow_dut, green_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b req=%b | ref=(clk=%0d,RYG=%b%b%b) dut=(clk=%0d,RYG=%b%b%b)",
                             $time, rst_n, pass_request,
                             clock_ref, red_ref, yellow_ref, green_ref,
                             clock_dut, red_dut, yellow_dut, green_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n        <= 1'b0;
        pass_request <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. Full normal cycle: 2 startup cycles + Red(10) + Green(60) + Yellow(5) + Red(10) = 87 cycles
        repeat (85) @(posedge clk);

        // 2. Test pass_request during RED (must NOT affect red countdown)
        while (!(red_ref && (clock_ref == 8'd6))) @(posedge clk);
        pass_request <= 1'b1;
        @(posedge clk);
        pass_request <= 1'b0;

        // 3. Test pass_request during GREEN with clock == 45 (> 10 -> shortens to 10!),
        //    then keep pass_request high at clock == 10 (must NOT stay at 10 -> decrements to 9!)
        while (!(green_ref && (clock_ref == 8'd46))) @(posedge clk);
        pass_request <= 1'b1;
        @(posedge clk); // sampled at clock==45 -> clock becomes 10
        @(posedge clk); // sampled at clock==10 -> clock becomes 9
        pass_request <= 1'b0;

        // 4. Test pass_request during GREEN with clock == 5 (<= 10 -> must NOT change!)
        while (!(green_ref && (clock_ref == 8'd6))) @(posedge clk);
        pass_request <= 1'b1;
        @(posedge clk); // sampled at clock==5 -> clock becomes 4
        pass_request <= 1'b0;

        // 5. Test pass_request during YELLOW (must NOT affect yellow countdown)
        while (!(yellow_ref && (clock_ref == 8'd4))) @(posedge clk);
        pass_request <= 1'b1;
        @(posedge clk);
        pass_request <= 1'b0;

        // 6. Test pass_request held continuously across entire GREEN phase (60 -> 10 -> 9..1 -> Yellow)
        while (!(red_ref && (clock_ref == 8'd2))) @(posedge clk);
        pass_request <= 1'b1;
        while (!yellow_ref) @(posedge clk);
        pass_request <= 1'b0;

        // 7. Test pass_request at clock == 12 (> 10 -> jumps to 10)
        while (!(green_ref && (clock_ref == 8'd13))) @(posedge clk);
        pass_request <= 1'b1;
        @(posedge clk); // sampled at clock==12 -> clock becomes 10
        pass_request <= 1'b0;

        // 8. Mid-cycle async rst_n=0 at negedge clk during YELLOW
        while (!(yellow_ref && (clock_ref == 8'd3))) @(posedge clk);
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Verify clean startup (clock 9, 8, Red 10..1, into Green)
        while (!(green_ref && (clock_ref == 8'd50))) @(posedge clk);

        // 9. Mid-cycle async rst_n=0 at negedge clk during GREEN
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Run through startup + Red + part of Green after second async reset
        repeat (20) @(posedge clk);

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
