`timescale 1 ps/1 ps

module tb();
    logic clk = 0;
    logic rst_n;
    logic data_ref, data_dut;

    always #5 clk = ~clk;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b ref=%b dut=%b", $time, rst_n, data_ref, data_dut);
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

        // Run 6 full periods (36 cycles)
        repeat (36) @(posedge clk);

        // Mid-sequence async reset while data==1 (at 3rd bit of sequence)
        repeat (3) @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // Run 4 more periods (24 cycles)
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
