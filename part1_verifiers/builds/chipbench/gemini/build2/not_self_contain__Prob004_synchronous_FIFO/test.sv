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

    logic       rst_n;
    logic       winc, rinc;
    logic [7:0] wdata;

    wire       wfull_ref, rempty_ref;
    wire [7:0] rdata_ref;
    wire       wfull_dut, rempty_dut;
    wire [7:0] rdata_dut;

    RefModule good1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .winc   (winc),
        .rinc   (rinc),
        .wdata  (wdata),
        .wfull  (wfull_ref),
        .rempty (rempty_ref),
        .rdata  (rdata_ref)
    );

    TopModule top_module1 (
        .clk    (clk),
        .rst_n  (rst_n),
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

    integer i, seed;
    logic next_w, next_r;

    initial begin
        seed = 32'h0404_5678;
        rst_n = 1'b0; winc = 1'b0; rinc = 1'b0; wdata = 8'd0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // 1. Read while empty (must not underflow)
        @(posedge clk); rinc <= 1'b1;
        repeat (3) @(posedge clk);
        rinc <= 1'b0;

        // 2. Simultaneous winc & rinc while empty (only write succeeds)
        @(posedge clk); winc <= 1'b1; rinc <= 1'b1; wdata <= 8'hAA;
        @(posedge clk); winc <= 1'b0; rinc <= 1'b1;
        @(posedge clk); rinc <= 1'b0;

        // 3. Fill FIFO completely (16 writes) + attempt 3 extra writes while full (overflow protection)
        for (i = 0; i < 19; i = i + 1) begin
            @(posedge clk);
            winc  <= 1'b1;
            rinc  <= 1'b0;
            wdata <= 8'h20 + i[7:0];
        end
        @(posedge clk); winc <= 1'b0;

        // 4. Drain FIFO completely (16 reads) + attempt 3 extra reads while empty
        for (i = 0; i < 19; i = i + 1) begin
            @(posedge clk);
            winc <= 1'b0;
            rinc <= 1'b1;
        end
        @(posedge clk); rinc <= 1'b0;

        // 5. Partial fill (8 entries) then 20 cycles of simultaneous read+write (wraparound test!)
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk);
            winc  <= 1'b1;
            rinc  <= 1'b0;
            wdata <= 8'h80 + i[7:0];
        end
        for (i = 0; i < 24; i = i + 1) begin
            @(posedge clk);
            winc  <= 1'b1;
            rinc  <= 1'b1;
            wdata <= 8'hA0 + i[7:0];
        end
        // Drain remaining 8 entries
        for (i = 0; i < 10; i = i + 1) begin
            @(posedge clk);
            winc <= 1'b0;
            rinc <= 1'b1;
        end
        @(posedge clk); rinc <= 1'b0;

        // 6. Mid-run synchronous-safe reset (works for both sync and async reset designs)
        for (i = 0; i < 5; i = i + 1) begin
            @(posedge clk);
            winc <= 1'b1; wdata <= 8'hD0 + i[7:0];
        end
        @(posedge clk); winc <= 1'b0;
        @(negedge clk); #3;
        rst_n = 1'b0;
        @(posedge clk);
        @(posedge clk);
        rst_n <= 1'b1;
        @(posedge clk);

        // 7. Randomized stress (avoid winc=1 & rinc=1 on exact cycle wfull==1)
        repeat (400) begin
            @(posedge clk);
            next_w = (($unsigned($random(seed))) % 2) == 0;
            next_r = (($unsigned($random(seed))) % 2) == 0;
            if (wfull_ref && next_w && next_r) begin
                next_w = 1'b0;
            end
            winc  <= next_w;
            rinc  <= next_r;
            wdata <= $random(seed);
        end

        // Final drain
        repeat (20) begin
            @(posedge clk);
            winc <= 1'b0;
            rinc <= 1'b1;
        end
        @(posedge clk); rinc <= 1'b0;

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
