`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, read_en, write_en;
    logic [7:0] read_addr, write_addr;
    logic [3:0] write_data;

    wire [3:0] read_data_ref, read_data_dut;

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

    wire tb_match = (read_data_ref === (read_data_ref ^ read_data_dut ^ read_data_ref));

    integer i, seed;
    logic       next_re, next_we;
    logic [7:0] next_ra, next_wa;

    initial begin
        seed = 32'h3030_CDEF;
        rst_n = 1'b0; read_en = 1'b0; write_en = 1'b0;
        read_addr = 8'd0; write_addr = 8'd0; write_data = 4'd0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // 1. Verify all 8 locations reset to 0000
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk);
            read_en <= 1'b1; read_addr <= i[7:0]; write_en <= 1'b0;
        end
        @(posedge clk); read_en <= 1'b0;

        // 2. Write distinct non-zero values to all 8 locations
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk);
            write_en <= 1'b1; write_addr <= i[7:0]; write_data <= 4'hF - i[3:0];
            read_en  <= 1'b0;
        end
        @(posedge clk); write_en <= 1'b0;

        // 3. Read back all 8 locations, interspersed with read_en=0 holds (change read_addr while read_en=0!)
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk);
            read_en <= 1'b1; read_addr <= i[7:0];
            @(posedge clk);
            read_en <= 1'b0; read_addr <= (i + 3) & 8'd7; // read_data MUST hold previous value!
        end

        // 4. Simultaneous read and write to distinct addresses
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk);
            write_en   <= 1'b1;
            write_addr <= i[7:0];
            write_data <= (i[3:0] + 4'd1);
            read_en    <= 1'b1;
            read_addr  <= (i + 1) & 8'd7;
        end
        @(posedge clk); write_en <= 1'b0; read_en <= 1'b1; read_addr <= 8'd7;
        @(posedge clk); read_en <= 1'b0;

        // 5. Async reset mid-cycle while read_data != 0 and RAM populated
        @(negedge clk);
        rst_n <= 1'b0; // read_data MUST immediately go 0 asynchronously, RAM cleared to 0!
        @(posedge clk);
        rst_n <= 1'b1;
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk);
            read_en <= 1'b1; read_addr <= i[7:0];
        end
        @(posedge clk); read_en <= 1'b0;

        // 6. Randomized read/write stress (avoiding simultaneous R+W to identical address)
        repeat (300) begin
            @(posedge clk);
            next_re = $random(seed);
            next_we = $random(seed);
            next_ra = {5'd0, $random(seed)} & 8'd7;
            next_wa = {5'd0, $random(seed)} & 8'd7;
            if (next_re && next_we && next_ra == next_wa) begin
                next_wa = (next_wa + 8'd1) & 8'd7;
            end
            read_en    <= next_re;
            write_en   <= next_we;
            read_addr  <= next_ra;
            write_addr <= next_wa;
            write_data <= $random(seed);
        end

        @(posedge clk); read_en <= 1'b0; write_en <= 1'b0;
        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk, negedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
