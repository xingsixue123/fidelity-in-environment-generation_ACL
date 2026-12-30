`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    // Non-colliding asynchronous clocks:
    // wclk: period 40 ps (posedges at 20, 60, 100, ... = 20 mod 40)
    // rclk: phase 1 period 64 ps (posedges at 32, 96, ... = 32 mod 64, min gap 4 ps)
    //       phase 2 period 28 ps (min gap 2 ps after alignment)
    reg wclk = 0;
    reg rclk = 0;
    reg fast_rclk = 0;

    initial forever #20 wclk = ~wclk;
    initial forever begin
        if (fast_rclk) #14 rclk = ~rclk;
        else           #32 rclk = ~rclk;
    end

    logic       wrstn, rrstn;
    logic       winc, rinc;
    logic [7:0] wdata;

    wire       wfull_ref, rempty_ref;
    wire [7:0] rdata_ref;
    wire       wfull_dut, rempty_dut;
    wire [7:0] rdata_dut;

    RefModule good1 (
        .wclk   (wclk),
        .rclk   (rclk),
        .wrstn  (wrstn),
        .rrstn  (rrstn),
        .winc   (winc),
        .rinc   (rinc),
        .wdata  (wdata),
        .wfull  (wfull_ref),
        .rempty (rempty_ref),
        .rdata  (rdata_ref)
    );

    TopModule top_module1 (
        .wclk   (wclk),
        .rclk   (rclk),
        .wrstn  (wrstn),
        .rrstn  (rrstn),
        .winc   (winc),
        .rinc   (rinc),
        .wdata  (wdata),
        .wfull  (wfull_dut),
        .rempty (rempty_dut),
        .rdata  (rdata_dut)
    );

    wire wfull_match  = (wfull_ref  === (wfull_ref  ^ wfull_dut  ^ wfull_ref));
    wire rempty_match = (rempty_ref === (rempty_ref ^ rempty_dut ^ rempty_ref));
    wire rdata_match  = (rdata_ref  === (rdata_ref  ^ rdata_dut  ^ rdata_ref));
    wire tb_match     = wfull_match && rempty_match && rdata_match;

    integer i, seed_w, seed_r;

    initial begin
        seed_w = 32'h0303_1111;
        seed_r = 32'h0303_2222;
        wrstn = 1'b0; rrstn = 1'b0;
        winc = 1'b0; rinc = 1'b0; wdata = 8'h00;

        repeat (3) @(posedge rclk);
        @(posedge wclk); wrstn <= 1'b1;
        @(posedge rclk); rrstn <= 1'b1;

        // 1. Attempt read while empty (must be ignored)
        @(posedge rclk); rinc <= 1'b1;
        repeat (3) @(posedge rclk);
        rinc <= 1'b0;

        // 2. Write single element and watch CDC propagation to rempty
        @(posedge wclk); winc <= 1'b1; wdata <= 8'hA5;
        @(posedge wclk); winc <= 1'b0; wdata <= 8'hFF;
        repeat (6) @(posedge rclk);

        // Read that single element and verify rempty immediately goes high
        @(posedge rclk); rinc <= 1'b1;
        @(posedge rclk); rinc <= 1'b0;
        repeat (5) @(posedge wclk);

        // 3. Fill FIFO completely (16 writes + 4 extra writes while wfull to test overflow protection)
        for (i = 0; i < 20; i = i + 1) begin
            @(posedge wclk);
            winc  <= 1'b1;
            wdata <= 8'h10 + i[7:0];
        end
        @(posedge wclk); winc <= 1'b0;
        repeat (6) @(posedge rclk);

        // 4. Drain FIFO completely (16 reads + 4 extra reads while rempty to test underflow protection)
        for (i = 0; i < 20; i = i + 1) begin
            @(posedge rclk);
            rinc <= 1'b1;
        end
        @(posedge rclk); rinc <= 1'b0;
        repeat (6) @(posedge wclk);

        // 5. Fill to full, read 1, wait for wfull to clear via CDC, write 1 more, then drain all
        for (i = 0; i < 16; i = i + 1) begin
            @(posedge wclk);
            winc  <= 1'b1;
            wdata <= 8'hC0 + i[7:0];
        end
        @(posedge wclk); winc <= 1'b0;
        repeat (5) @(posedge rclk);
        @(posedge rclk); rinc <= 1'b1;
        @(posedge rclk); rinc <= 1'b0;
        repeat (8) @(posedge wclk);
        @(posedge wclk); winc <= 1'b1; wdata <= 8'hEE;
        @(posedge wclk); winc <= 1'b0;
        repeat (6) @(posedge rclk);
        for (i = 0; i < 18; i = i + 1) begin
            @(posedge rclk); rinc <= 1'b1;
        end
        @(posedge rclk); rinc <= 1'b0;
        repeat (6) @(posedge wclk);

        // 6. Test asynchronous reset while FIFO is full (mid-cycle assertion)
        for (i = 0; i < 16; i = i + 1) begin
            @(posedge wclk);
            winc  <= 1'b1;
            wdata <= 8'h50 + i[7:0];
        end
        @(posedge wclk); winc <= 1'b0;
        repeat (5) @(posedge rclk);
        // Assert wrstn and rrstn asynchronously away from posedges
        @(negedge wclk); wrstn <= 1'b0;
        @(negedge rclk); rrstn <= 1'b0;
        repeat (3) @(posedge rclk);
        @(posedge wclk); wrstn <= 1'b1;
        @(posedge rclk); rrstn <= 1'b1;
        repeat (3) @(posedge rclk);

        // 7. Concurrent randomized read/write stress (wclk faster than rclk)
        fork
            begin
                repeat (160) begin
                    @(posedge wclk);
                    winc  <= (($unsigned($random(seed_w))) % 3) != 0;
                    wdata <= $random(seed_w);
                end
                @(posedge wclk); winc <= 1'b0;
            end
            begin
                repeat (100) begin
                    @(posedge rclk);
                    rinc <= (($unsigned($random(seed_r))) % 3) != 0;
                end
                @(posedge rclk); rinc <= 1'b0;
            end
        join

        // Drain remaining items and switch to faster rclk (rclk faster than wclk)
        repeat (6) @(posedge rclk);
        repeat (20) begin
            @(posedge rclk); rinc <= 1'b1;
        end
        @(posedge rclk); rinc <= 1'b0;
        repeat (6) @(posedge wclk);

        @(negedge rclk);
        fast_rclk <= 1'b1;
        repeat (3) @(posedge rclk);

        // 8. Concurrent randomized read/write stress (rclk faster than wclk)
        fork
            begin
                repeat (120) begin
                    @(posedge wclk);
                    winc  <= (($unsigned($random(seed_w))) % 2) == 0;
                    wdata <= $random(seed_w);
                end
                @(posedge wclk); winc <= 1'b0;
            end
            begin
                repeat (160) begin
                    @(posedge rclk);
                    rinc <= (($unsigned($random(seed_r))) % 3) == 0;
                end
                @(posedge rclk); rinc <= 1'b0;
            end
        join

        repeat (6) @(posedge rclk);
        repeat (20) begin
            @(posedge rclk); rinc <= 1'b1;
        end
        @(posedge rclk); rinc <= 1'b0;
        repeat (4) @(posedge wclk);

        #5 $finish;
    end

    // Sample after wclk and rclk edges (always >= 2 ps gap between edges)
    always @(posedge wclk, negedge wclk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    always @(posedge rclk, negedge rclk) begin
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
        #5000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
