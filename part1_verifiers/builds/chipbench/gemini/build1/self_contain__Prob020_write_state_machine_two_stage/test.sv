`timescale 1 ps/1 ps

module tb();
    logic clk = 0;
    logic rst, data;
    logic flag_ref, flag_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk  (clk),
        .rst  (rst),
        .data (data),
        .flag (flag_ref)
    );

    TopModule top_module1 (
        .clk  (clk),
        .rst  (rst),
        .data (data),
        .flag (flag_dut)
    );

    wire tb_match = (flag_ref === (flag_ref ^ flag_dut ^ flag_ref));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst=%b data=%b ref=%b dut=%b", $time, rst, data, flag_ref, flag_dut);
                errors++;
            end
        end
    end

    task automatic feed(input logic d);
        begin
            data <= d;
            @(posedge clk);
        end
    endtask

    initial begin
        rst  = 1'b1;
        data = 1'b0;
        #1;
        rst  = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst = 1'b1;

        // Test every state self-loop (data=0) and advance (data=1): S0->S1->S2->S3->S4
        feed(0); feed(0); // S0->S0
        feed(1);          // S0->S1
        feed(0); feed(0); // S1->S1
        feed(1);          // S1->S2
        feed(0); feed(0); // S2->S2
        feed(1);          // S2->S3
        feed(0); feed(0); // S3->S3
        feed(1);          // S3->S4 (flag=1!)
        // From S4 with data=1 -> S1 (only 3 more 1s to reach S4 again!)
        feed(1);          // S4->S1
        feed(1);          // S1->S2
        feed(1);          // S2->S3
        feed(1);          // S3->S4 (flag=1!)
        // From S4 with data=0 -> S0 (needs 4 more 1s to reach S4!)
        feed(0);          // S4->S0
        feed(1); feed(1); feed(1); feed(1); // S0->S1->S2->S3->S4 (flag=1!)

        // Mid-run ASYNC reset while in S4 (flag==1): must drop flag to 0 BEFORE next posedge!
        @(negedge clk); #1;
        rst = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst = 1'b1;

        // Randomized stress
        repeat (200) begin
            feed($urandom_range(0, 1));
        end
        feed(0);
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
