`timescale 1 ps/1 ps

module tb();
    logic clk = 0;
    logic rst, d1, d2, sel;
    logic out1_ref, out2_ref, out3_ref;
    logic out1_dut, out2_dut, out3_dut;

    always #5 clk = ~clk;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst=%b sel=%b d1=%b d2=%b ref=%b dut=%b",
                             $time, rst, sel, d1, d2, ref_vec, dut_vec);
                errors++;
            end
        end
    end

    task automatic step(input logic s, input logic c1, input logic c2);
        begin
            sel <= s;
            d1  <= c1;
            d2  <= c2;
            @(posedge clk);
        end
    endtask

    initial begin
        rst = 1'b1;
        d1  = 1'b0;
        d2  = 1'b0;
        sel = 1'b0;
        #1;
        rst = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst = 1'b1;

        // 1. sel=0 (1.5 yuan): 0.5 + 0.5 + 0.5 -> out1=1, out3=0
        step(0, 1, 0); step(0, 1, 0); step(0, 1, 0);
        // Coin presented during dispense cycle MUST NOT be counted!
        step(0, 0, 1);
        // Verify machine is back to 0: adding 1.0 gives only 1.0 (not 2.0!)
        step(0, 0, 1);
        // Add 1.0 more -> 2.0 yuan -> out1=1, out3=1 (change!)
        step(0, 0, 1);
        step(0, 0, 0);

        // 2. Simultaneous d1=1 & d2=1 -> only d1 (+0.5) counts!
        step(0, 1, 1); // 0.5
        step(0, 1, 1); // 1.0
        step(0, 1, 1); // 1.5 -> out1=1, out3=0
        step(0, 0, 0);

        // 3. sel=1 (2.5 yuan): 1.0 + 1.0 + 0.5 -> out2=1, out3=0
        step(1, 0, 1); step(1, 0, 1); step(1, 1, 0);
        step(1, 0, 0);

        // 4. sel=1 (2.5 yuan): 1.0 + 1.0 + 1.0 = 3.0 -> out2=1, out3=1
        step(1, 0, 1); step(1, 0, 1); step(1, 0, 1);
        step(1, 1, 0); // ignored during dispense
        step(1, 0, 0);

        // 5. Switch sel from 1 to 0 when accumulated 2.0 yuan -> immediate out1=1, out3=1!
        step(1, 0, 1); // 1.0
        step(1, 0, 1); // 2.0
        step(0, 0, 0); // switch sel=0 -> dispenses bev1 + change!
        step(0, 0, 0);

        // 6. Async reset right during dispense (must immediately clear out1/out2/out3 to 0!)
        step(0, 0, 1); step(0, 0, 1); // amt=4 -> out1=1, out3=1
        @(negedge clk); #1;
        rst = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst = 1'b1;

        // 7. Randomized stress
        repeat (250) begin
            step($urandom_range(0, 1), $urandom_range(0, 1), $urandom_range(0, 1));
        end
        step(0, 0, 0);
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
