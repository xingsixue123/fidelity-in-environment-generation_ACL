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
        int k;
        rst  = 1'b1;
        data = 1'b0;
        #1;
        rst  = 1'b0;

        // Hold active-low reset across 2 rising edges (accepts both sync and async reset)
        repeat (2) @(posedge clk);
        check_en <= 1'b1;
        rst      <= 1'b1;

        // Prompt example: "10110111" -> detected twice!
        feed(1); feed(0); feed(1); feed(1); feed(0); feed(1); feed(1); feed(1);
        feed(0); feed(0);

        // Triple overlap: "1011011011" -> detected 3 times!
        feed(1); feed(0); feed(1); feed(1); feed(0); feed(1); feed(1); feed(0); feed(1); feed(1);
        feed(0); feed(0);

        // Edge transitions: S3+0->S2 ("101011"), S1+1->S1 ("111011"), S4+1->S1 ("10111011")
        feed(1); feed(0); feed(1); feed(0); feed(1); feed(1); feed(0); feed(0);
        feed(1); feed(1); feed(1); feed(0); feed(1); feed(1); feed(0); feed(0);
        feed(1); feed(0); feed(1); feed(1); feed(1); feed(0); feed(1); feed(1); feed(0); feed(0);

        // Mid-run reset from S3 (flag==0 so sync/async agree!)
        feed(1); feed(0); feed(1);
        rst <= 1'b0;
        repeat (2) @(posedge clk);
        rst <= 1'b1;
        // Feed 1 right after reset: must NOT trigger match!
        feed(1); feed(0); feed(1); feed(1); feed(0); feed(0);

        // Randomized bitstream
        for (k = 0; k < 300; k++) begin
            feed($urandom_range(0, 1));
        end
        feed(0); feed(0);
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
