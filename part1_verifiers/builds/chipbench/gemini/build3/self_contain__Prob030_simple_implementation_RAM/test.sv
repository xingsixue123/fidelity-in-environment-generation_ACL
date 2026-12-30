`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    logic       rst_n;
    logic       read_en;
    logic       write_en;
    logic [7:0] read_addr;
    logic [7:0] write_addr;
    logic [3:0] write_data;
    wire  [3:0] read_data_ref, read_data_dut;

    RefModule good1 (
        .clk        (clk),
        .rst_n      (rst_n),
        .read_en    (read_en),
        .write_en   (write_en),
        .read_addr  (read_addr),
        .write_addr (write_addr),
        .write_data (write_data),
        .read_data  (read_data_ref)
    );

    TopModule top_module1 (
        .clk        (clk),
        .rst_n      (rst_n),
        .read_en    (read_en),
        .write_en   (write_en),
        .read_addr  (read_addr),
        .write_addr (write_addr),
        .write_data (write_data),
        .read_data  (read_data_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (read_data_ref === (read_data_ref ^ read_data_dut ^ read_data_ref));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b re=%b ra=%0d we=%b wa=%0d wd=%h | ref=%h dut=%h",
                             $time, rst_n, read_en, read_addr, write_en, write_addr, write_data,
                             read_data_ref, read_data_dut);
                errors++;
            end
        end
    end

    integer i, seed;
    logic       r_en, w_en;
    logic [7:0] r_addr, w_addr;
    logic [3:0] w_data;

    initial begin
        rst_n      <= 1'b0;
        read_en    <= 1'b0;
        write_en   <= 1'b0;
        read_addr  <= 8'd0;
        write_addr <= 8'd0;
        write_data <= 4'h0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. After initial reset, read all 8 addresses (must all be 0)
        for (i = 0; i < 8; i = i + 1) begin
            read_en   <= 1'b1;
            read_addr <= i[7:0];
            @(posedge clk);
        end
        read_en <= 1'b0;
        @(posedge clk);

        // 2. Write distinct non-zero data to all 8 addresses
        for (i = 0; i < 8; i = i + 1) begin
            write_en   <= 1'b1;
            write_addr <= i[7:0];
            write_data <= (i[3:0] + 4'h3) ^ 4'h5;
            @(posedge clk);
        end
        write_en <= 1'b0;
        @(posedge clk);

        // 3. Read all 8 addresses back in forward and reverse order
        for (i = 0; i < 8; i = i + 1) begin
            read_en   <= 1'b1;
            read_addr <= i[7:0];
            @(posedge clk);
        end
        for (i = 7; i >= 0; i = i - 1) begin
            read_en   <= 1'b1;
            read_addr <= i[7:0];
            @(posedge clk);
        end

        // 4. Hold behavior when read_en == 0 (even while read_addr changes and write_en == 1)
        read_en    <= 1'b0;
        read_addr  <= 8'd3;
        write_en   <= 1'b1;
        write_addr <= 8'd0;
        write_data <= 4'hF;
        @(posedge clk);
        read_addr  <= 8'd5;
        write_en   <= 1'b0;
        write_data <= 4'hA;
        @(posedge clk);
        read_addr  <= 8'd7;
        @(posedge clk);

        // Verify write_en == 0 did not overwrite addr 0 (still 4'hF)
        read_en   <= 1'b1;
        read_addr <= 8'd0;
        @(posedge clk);

        // 5. Simultaneous read + write to DIFFERENT addresses
        for (i = 0; i < 8; i = i + 1) begin
            read_en    <= 1'b1;
            read_addr  <= i[7:0];
            write_en   <= 1'b1;
            write_addr <= ((i + 3) & 7);
            write_data <= (4'hF - i[3:0]);
            @(posedge clk);
        end
        read_en  <= 1'b0;
        write_en <= 1'b0;
        @(posedge clk);

        // Read back a known non-zero value before testing async reset
        read_en   <= 1'b1;
        read_addr <= 8'd3; // holds 4'hF
        @(posedge clk);
        read_en   <= 1'b0;

        // 6. Async reset at negedge clk while read_data != 0 (must clear read_data immediately!)
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Overwrite ALL 8 addresses before reading again (so both RAM-reset and read_data-only-reset designs pass)
        for (i = 0; i < 8; i = i + 1) begin
            read_en    <= 1'b0;
            write_en   <= 1'b1;
            write_addr <= i[7:0];
            write_data <= (i[3:0] * 4'd2) + 4'd1;
            @(posedge clk);
        end
        write_en <= 1'b0;
        @(posedge clk);

        // 7. Randomized stress (addresses 0..7 only, never simultaneous read+write to same address)
        seed = 32'h3030_ABCD;
        for (i = 0; i < 250; i = i + 1) begin
            r_en   = $random(seed);
            w_en   = $random(seed);
            r_addr = {$random(seed)} & 8'd7;
            w_addr = {$random(seed)} & 8'd7;
            w_data = $random(seed);
            if (r_en && w_en && (r_addr == w_addr))
                r_addr = (r_addr + 8'd1) & 8'd7;

            read_en    <= r_en;
            write_en   <= w_en;
            read_addr  <= r_addr;
            write_addr <= w_addr;
            write_data <= w_data;
            @(posedge clk);
        end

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
