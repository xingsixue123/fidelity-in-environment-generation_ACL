module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedge at 5, 15, ...

    reg  rst;
    wire o_ref, o_dut;

    RefModule good1 (.clk_in(clk), .rst(rst), .clk_out(o_ref));
    TopModule top_module1 (.clk_in(clk), .rst(rst), .clk_out(o_dut));

    integer errors = 0, samples = 0, shown = 0;
    integer ncyc = 0;

    task automatic cmp;
        begin
            samples = samples + 1;
            if (o_ref !== o_dut) begin
                errors = errors + 1;
                if (shown < 10) begin
                    shown = shown + 1;
                    $display("MISMATCH t=%0t rst=%b : ref clk_out=%b dut=%b", $time, rst, o_ref, o_dut);
                end
            end
        end
    endtask

    // One cycle, called at P+3: reset level rs applied at P+3, level rm at P+6 (both away from clock edges).
    // Samples at P+5, P+8, P+9 and (next posedge) P'+2 (never within 1 unit after a clock/reset event). Returns at P'+3.
    task automatic cyc(input rs, input rm);
        begin
            rst = rs;
            #2; cmp;                  // P+5 (>= 2 units after the reset/edge events: tolerates `<= #1` register delays)
            #1; rst = rm;             // P+6
            #2; cmp;                  // P+8
            #1; cmp;                  // P+9
            @(posedge clk);
            #2; cmp;                  // P'+2
            #1;                       // P'+3
            ncyc = ncyc + 1;
        end
    endtask

    task automatic run(input integer n);
        integer k;
        begin for (k = 0; k < n; k = k + 1) cyc(1, 1); end
    endtask

    integer i, j, ph;
    reg [31:0] r;
    initial begin
        rst = 1;
        #1 rst = 0;                   // falling edge at t=1: asynchronous reset
        #2; cmp;                      // t=3: clk_out must already be 0 (async reset)
        @(posedge clk); #2; cmp;      // t=7
        #1;                           // P+3
        cyc(0, 0); cyc(0, 0);
        cyc(0, 1);                    // release mid-cycle
        run(87 * 6 + 5);              // several complete super-periods from the release
        // reset (glitch pulse, no clock edge inside) at each of the 87 phases of the super-period
        for (ph = 0; ph < 87; ph = ph + 1) begin
            run(ph + 87 * (ph % 2));
            cyc(0, 1);
            run(3 + (ph % 5));
        end
        // reset held across one/two edges at each of the 87 phases
        for (ph = 0; ph < 87; ph = ph + 1) begin
            run(2 + ph);
            if (ph % 2) begin cyc(0, 0); cyc(0, 1); end else begin cyc(1, 0); cyc(1, 1); end
            run(ph % 4);
        end
        // long free run
        run(87 * 40);
        // random resets
        for (i = 0; i < 2500; i = i + 1) begin
            r = $urandom;
            if (r[6:0] < 4) begin
                case (r[8:7])
                    0: cyc(0, 1);
                    1: begin cyc(0, 0); cyc(0, 1); end
                    2: begin cyc(1, 0); cyc(1, 1); end
                    3: begin cyc(0, 0); cyc(0, 0); cyc(1, 1); end
                endcase
            end else run(1 + r[9:8] * 7 + r[12:10]);
        end
        run(87 * 3);
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
        $display("Simulation finished at %0d", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
