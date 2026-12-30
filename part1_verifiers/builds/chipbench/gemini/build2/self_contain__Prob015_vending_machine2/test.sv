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

    logic rst, d1, d2, sel;
    wire  out1_ref, out2_ref, out3_ref;
    wire  out1_dut, out2_dut, out3_dut;

    RefModule good1 (
        .clk  (clk),
        .rst  (rst),
        .d1   (d1),
        .d2   (d2),
        .sel  (sel),
        .out1 (out1_ref),
        .out2 (out2_ref),
        .out3 (out3_ref)
    );

    TopModule top_module1 (
        .clk  (clk),
        .rst  (rst),
        .d1   (d1),
        .d2   (d2),
        .sel  (sel),
        .out1 (out1_dut),
        .out2 (out2_dut),
        .out3 (out3_dut)
    );

    wire [2:0] ref_vec = {out1_ref, out2_ref, out3_ref};
    wire [2:0] dut_vec = {out1_dut, out2_dut, out3_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    task automatic step(input logic c1, input logic c2, input logic s);
        begin
            @(posedge clk);
            d1  <= c1;
            d2  <= c2;
            sel <= s;
        end
    endtask

    integer seed;

    initial begin
        seed = 32'h1515_6789;
        rst = 1'b0; d1 = 1'b0; d2 = 1'b0; sel = 1'b0;

        repeat (2) @(posedge clk);
        rst <= 1'b1;

        // 1. Beverage 1 (sel=0, price 1.5): exact 0.5 + 0.5 + 0.5 (sustained level d1=1!)
        step(1, 0, 0); step(1, 0, 0); step(1, 0, 0);
        // Now out1=1, out3=0; present d2=1 during dispensing cycle -> must NOT be counted!
        step(0, 1, 0);
        step(0, 0, 0);

        // 2. Beverage 1 (sel=0, price 1.5): 1.0 + 1.0 = 2.0 -> out1=1, out3=1 (change!)
        step(0, 1, 0); step(0, 1, 0);
        step(1, 0, 0); // dispensing cycle: d1 ignored
        step(0, 0, 0);

        // 3. Beverage 1: both d1=1 & d2=1 simultaneously -> only d1 (+0.5) counts!
        step(1, 1, 0); step(1, 1, 0); step(1, 1, 0); // 0.5 + 0.5 + 0.5 = 1.5 -> out1=1, out3=0
        step(0, 0, 0);

        // 4. Beverage 2 (sel=1, price 2.5): exact 1.0 + 1.0 + 0.5 = 2.5 -> out2=1, out3=0
        step(0, 1, 1); step(0, 1, 1); step(1, 0, 1);
        step(0, 1, 1); // dispensing cycle: d2 ignored
        step(0, 0, 1);

        // 5. Beverage 2 (sel=1, price 2.5): 1.0 + 1.0 + 1.0 = 3.0 -> out2=1, out3=1
        step(0, 1, 1); step(0, 1, 1); step(0, 1, 1);
        step(0, 0, 1);

        // 6. Mid-accumulation sel switch: insert 2.0 under sel=1, then switch to sel=0 -> immediate out1=1, out3=1
        step(0, 1, 1); step(0, 1, 1);
        step(0, 0, 0); // sel switches to 0 while amount==4 -> out1=1, out3=1
        step(0, 0, 0); // amount reset to 0

        // 7. Async reset right while out1=1, out3=1 (at negedge clk -> outputs MUST drop to 0 immediately!)
        step(0, 1, 0); step(0, 1, 0);
        @(posedge clk); d1 <= 1'b0; d2 <= 1'b0;
        @(negedge clk);
        rst <= 1'b0; // out1 and out3 MUST immediately drop to 0!
        @(posedge clk);
        rst <= 1'b1;
        step(0, 0, 0);

        // 7b. Async reset pulse strictly between posedges (proves internal amount resets asynchronously!)
        step(0, 1, 0); // amount becomes 2 (1.0 yuan)
        @(posedge clk); d1 <= 1'b1; d2 <= 1'b0; sel <= 1'b0;
        #2; rst = 1'b0;
        @(negedge clk); #2; rst = 1'b1; // released before next posedge!
        @(posedge clk); d1 <= 1'b0; // async reset: amount=0+1=1 (out1=0); sync reset missed pulse: amount=2+1=3 (out1=1)!
        step(0, 0, 0);

        // 8. Randomized stress
        repeat (300) begin
            step($random(seed), $random(seed), (($unsigned($random(seed)) % 5) == 0) ? ~sel : sel);
        end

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
