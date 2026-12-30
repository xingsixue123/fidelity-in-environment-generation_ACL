`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst;
    reg d1;
    reg d2;
    reg sel;

    wire out1_ref, out1_dut;
    wire out2_ref, out2_dut;
    wire out3_ref, out3_dut;

    RefModule u_ref (
        .clk  (clk),
        .rst  (rst),
        .d1   (d1),
        .d2   (d2),
        .sel  (sel),
        .out1 (out1_ref),
        .out2 (out2_ref),
        .out3 (out3_ref)
    );

    TopModule u_dut (
        .clk  (clk),
        .rst  (rst),
        .d1   (d1),
        .d2   (d2),
        .sel  (sel),
        .out1 (out1_dut),
        .out2 (out2_dut),
        .out3 (out3_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [2:0] ref_vec = {out1_ref, out2_ref, out3_ref};
    wire [2:0] dut_vec = {out1_dut, out2_dut, out3_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst=%b sel=%b d1=%b d2=%b | ref=(%b,%b,%b) dut=(%b,%b,%b)",
                             $time, rst, sel, d1, d2,
                             out1_ref, out2_ref, out3_ref,
                             out1_dut, out2_dut, out3_dut);
                errors++;
            end
        end
    end

    task automatic step(input reg t_d1, input reg t_d2, input reg t_sel);
        begin
            d1  <= t_d1;
            d2  <= t_d2;
            sel <= t_sel;
            @(posedge clk);
        end
    endtask

    integer i, seed;
    reg [31:0] rval;

    initial begin
        rst <= 1'b0;
        d1  <= 1'b0;
        d2  <= 1'b0;
        sel <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst <= 1'b1;

        // 1. Beverage 1 (sel=0, price=1.5): exact pay via 3x d1
        step(1'b1, 1'b0, 1'b0); // 0.5
        step(1'b1, 1'b0, 1'b0); // 1.0
        step(1'b1, 1'b0, 1'b0); // 1.5 -> out1=1, out3=0
        step(1'b0, 1'b0, 1'b0); // dispenses, amount->0

        // 2. Beverage 1 exact pay via d1 + d2, and d2 + d1
        step(1'b1, 1'b0, 1'b0); // 0.5
        step(1'b0, 1'b1, 1'b0); // 1.5 -> out1=1, out3=0
        step(1'b0, 1'b0, 1'b0); // amount->0
        step(1'b0, 1'b1, 1'b0); // 1.0
        step(1'b1, 1'b0, 1'b0); // 1.5 -> out1=1, out3=0
        step(1'b0, 1'b0, 1'b0); // amount->0

        // 3. Beverage 1 overpay via d2 + d2 (2.0 yuan -> out1=1, out3=1)
        step(1'b0, 1'b1, 1'b0); // 1.0
        step(1'b0, 1'b1, 1'b0); // 2.0 -> out1=1, out3=1
        step(1'b0, 1'b0, 1'b0); // amount->0

        // 4. Beverage 2 (sel=1, price=2.5): exact pay via 5x d1
        step(1'b1, 1'b0, 1'b1); // 0.5
        step(1'b1, 1'b0, 1'b1); // 1.0
        step(1'b1, 1'b0, 1'b1); // 1.5
        step(1'b1, 1'b0, 1'b1); // 2.0
        step(1'b1, 1'b0, 1'b1); // 2.5 -> out2=1, out3=0
        step(1'b0, 1'b0, 1'b1); // amount->0

        // 5. Beverage 2 exact pay via d2 + d2 + d1
        step(1'b0, 1'b1, 1'b1); // 1.0
        step(1'b0, 1'b1, 1'b1); // 2.0
        step(1'b1, 1'b0, 1'b1); // 2.5 -> out2=1, out3=0
        step(1'b0, 1'b0, 1'b1); // amount->0

        // 6. Beverage 2 overpay via 3x d2 (3.0 yuan -> out2=1, out3=1)
        step(1'b0, 1'b1, 1'b1); // 1.0
        step(1'b0, 1'b1, 1'b1); // 2.0
        step(1'b0, 1'b1, 1'b1); // 3.0 -> out2=1, out3=1
        step(1'b0, 1'b0, 1'b1); // amount->0

        // 7. Simultaneous d1=1 & d2=1 priority test (d1 wins -> +0.5 only!)
        step(1'b1, 1'b1, 1'b0); // 0.5
        step(1'b1, 1'b1, 1'b0); // 1.0 (NOT 2.0!)
        step(1'b1, 1'b1, 1'b0); // 1.5 -> out1=1, out3=0 (exact, NO change!)
        step(1'b0, 1'b0, 1'b0); // amount->0

        // 8. Coin presented during dispense cycle MUST BE IGNORED
        step(1'b0, 1'b1, 1'b0); // 1.0
        step(1'b1, 1'b0, 1'b0); // 1.5 -> out1=1
        step(1'b0, 1'b1, 1'b0); // d2=1 during dispense cycle -> ignored! amount->0
        step(1'b0, 1'b1, 1'b0); // 1.0 (NOT 2.0 -> must NOT dispense!)
        step(1'b0, 1'b0, 1'b0); // holds 1.0
        step(1'b1, 1'b0, 1'b0); // 1.5 -> out1=1
        step(1'b1, 1'b0, 1'b0); // d1=1 during dispense cycle -> ignored! amount->0
        step(1'b0, 1'b0, 1'b0);

        // 9. Dynamic sel switching mid-accumulation
        // 9a: Accumulate 2.0 under sel=1, switch sel=0 -> out1=1, out3=1
        step(1'b0, 1'b1, 1'b1); // 1.0
        step(1'b0, 1'b1, 1'b1); // 2.0 (sel=1 -> no dispense yet)
        step(1'b0, 1'b0, 1'b0); // during this cycle sel=0 & amount=4 -> out1=1, out3=1! clears at edge
        step(1'b0, 1'b0, 1'b0); // amount==0

        // 9b: Accumulate 1.5 under sel=1, switch sel=0 -> out1=1, out3=0
        step(1'b0, 1'b1, 1'b1); // 1.0
        step(1'b1, 1'b0, 1'b1); // 1.5 (sel=1 -> no dispense yet)
        step(1'b0, 1'b0, 1'b0); // sel=0 & amount=3 -> out1=1, out3=0! clears at edge
        step(1'b0, 1'b0, 1'b0);

        // 9c: Accumulate 3.0 under sel=1, switch sel=0 mid-dispense cycle -> out1=1, out3=1 (1 coin change)
        step(1'b0, 1'b1, 1'b1); // 1.0
        step(1'b0, 1'b1, 1'b1); // 2.0
        step(1'b0, 1'b1, 1'b1); // 3.0 -> out2=1, out3=1
        @(negedge clk);
        sel <= 1'b0;            // mid-cycle switch: out1=1, out2=0, out3=1!
        @(posedge clk);         // clears amount->0
        step(1'b0, 1'b0, 1'b0);

        // 10. Async reset at negedge clk while out1=1, out3=1
        step(1'b0, 1'b1, 1'b0); // 1.0
        step(1'b0, 1'b1, 1'b0); // 2.0 -> out1=1, out3=1
        @(negedge clk);
        rst <= 1'b0;            // must clear amount, out1, out2, out3 immediately!
        @(posedge clk);
        rst <= 1'b1;

        // 11. Async reset at negedge clk while out2=1, out3=1
        step(1'b0, 1'b1, 1'b1); // 1.0
        step(1'b0, 1'b1, 1'b1); // 2.0
        step(1'b0, 1'b1, 1'b1); // 3.0 -> out2=1, out3=1
        @(negedge clk);
        rst <= 1'b0;
        @(posedge clk);
        rst <= 1'b1;

        // 12. Between-edge async reset mid-accumulation (amount=2.0 under sel=1):
        //     clears amount immediately without waiting for a clock edge
        step(1'b0, 1'b1, 1'b1); // 1.0
        step(1'b0, 1'b1, 1'b1); // 2.0
        @(negedge clk);
        rst <= 1'b0;
        #2;
        rst <= 1'b1; // released before next posedge clk
        step(1'b1, 1'b0, 1'b1); // 0.5 only -> must NOT dispense!
        step(1'b0, 1'b0, 1'b1);

        // 13. Randomized stress (~400 cycles)
        seed = 32'h1515_D00D;
        for (i = 0; i < 400; i = i + 1) begin
            rval = $random(seed);
            step(rval[0], rval[1], rval[2]);
        end

        step(1'b0, 1'b0, 1'b0);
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
