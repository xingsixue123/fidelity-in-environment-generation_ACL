`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n;

    wire data_ref;
    wire data_dut;

    RefModule u_ref (
        .clk   (clk),
        .rst_n (rst_n),
        .data  (data_ref)
    );

    TopModule u_dut (
        .clk   (clk),
        .rst_n (rst_n),
        .data  (data_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (data_ref === (data_ref ^ data_dut ^ data_ref));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b | ref=%b dut=%b",
                             $time, rst_n, data_ref, data_dut);
                errors++;
            end
        end
    end

    integer phase;

    initial begin
        rst_n <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. Run for 8 full periods (48 clocks) continuously
        repeat (48) @(posedge clk);

        // 2. Async reset at negedge clk at every phase (1..6) of the 6-bit sequence
        for (phase = 1; phase <= 6; phase = phase + 1) begin
            @(negedge clk);
            rst_n <= 1'b0; // immediately clears data to 0 before next posedge
            @(posedge clk);
            rst_n <= 1'b1;
            repeat (phase) @(posedge clk);
        end

        // 3. Final reset and 4 more full periods to confirm clean restart
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        @(posedge clk);
        rst_n <= 1'b1;
        repeat (24) @(posedge clk);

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
