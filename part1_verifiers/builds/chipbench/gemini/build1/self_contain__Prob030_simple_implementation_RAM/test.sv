`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n, read_en, write_en;
    logic [7:0] read_addr, write_addr;
    logic [3:0] write_data;
    logic [3:0] read_data_ref, read_data_dut;

    always #5 clk = ~clk;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 15)
                    $display("Mismatch at time %0t: rst_n=%b re=%b ra=%0d we=%b wa=%0d wd=%h ref=%h dut=%h",
                             $time, rst_n, read_en, read_addr, write_en, write_addr, write_data, read_data_ref, read_data_dut);
                errors++;
            end
        end
    end

    initial begin
        int i;
        rst_n      = 1'b1;
        read_en    = 1'b0;
        write_en   = 1'b0;
        read_addr  = 8'd0;
        write_addr = 8'd0;
        write_data = 4'd0;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // 1. Read all 8 addresses right after reset (must all be initialized to 0000!)
        for (i = 0; i < 8; i++) begin
            read_en   <= 1'b1;
            read_addr <= i[7:0];
            @(posedge clk);
        end
        read_en <= 1'b0;

        // 2. Write distinct values to all 8 locations
        for (i = 0; i < 8; i++) begin
            write_en   <= 1'b1;
            write_addr <= i[7:0];
            write_data <= 4'h8 + i[3:0];
            @(posedge clk);
        end
        write_en <= 1'b0;

        // 3. Read all 8 locations back, plus verify read_en=0 holds previous read_data
        for (i = 0; i < 8; i++) begin
            read_en   <= 1'b1;
            read_addr <= i[7:0];
            @(posedge clk);
            if (i == 3 || i == 7) begin
                read_en   <= 1'b0;
                read_addr <= 8'd0; // address changes while read_en=0 -> read_data must HOLD!
                repeat (2) @(posedge clk);
            end
        end
        read_en <= 1'b0;

        // 4. Simultaneous read & write to DIFFERENT addresses
        for (i = 0; i < 8; i++) begin
            write_en   <= 1'b1;
            write_addr <= i[7:0];
            write_data <= 4'hF - i[3:0];
            read_en    <= 1'b1;
            read_addr  <= (7 - i) & 8'h7;
            @(posedge clk);
        end

        // 5. Simultaneous read & write to the SAME address (read gets old pre-write value)
        write_en <= 1'b1; write_addr <= 8'd2; write_data <= 4'h5;
        read_en  <= 1'b1; read_addr  <= 8'd2;
        @(posedge clk);
        // Next cycle read same address again -> now sees 4'h5!
        write_en <= 1'b0;
        @(posedge clk);

        // 6. Mid-run async reset while read_data != 0 (must immediately clear read_data to 0!)
        @(negedge clk); #1;
        rst_n = 1'b0;
        read_en = 1'b0;
        write_en = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // Rewrite all 8 locations cleanly after mid-run reset before randomized stress
        for (i = 0; i < 8; i++) begin
            write_en   <= 1'b1;
            write_addr <= i[7:0];
            write_data <= i[3:0] ^ 4'hA;
            @(posedge clk);
        end

        // 7. Randomized dual-port stress (addresses strictly in 0..7)
        repeat (200) begin
            read_en    <= $urandom_range(0, 1);
            write_en   <= $urandom_range(0, 1);
            read_addr  <= $urandom_range(0, 7);
            write_addr <= $urandom_range(0, 7);
            write_data <= $urandom_range(0, 15);
            @(posedge clk);
        end
        read_en  <= 1'b0;
        write_en <= 1'b0;
        @(posedge clk);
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
