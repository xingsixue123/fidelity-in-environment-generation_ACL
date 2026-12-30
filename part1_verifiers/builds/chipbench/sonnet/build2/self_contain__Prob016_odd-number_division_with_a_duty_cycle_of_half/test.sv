module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedge at 5, 15, ... ; negedge at 10, 20, ...

    reg  rst;
    wire o_ref, o_dut;

    RefModule good1 (.clk_in(clk), .rst(rst), .clk_out7(o_ref));
    TopModule top_module1 (.clk_in(clk), .rst(rst), .clk_out7(o_dut));

    integer errors = 0, samples = 0, shown = 0;
    reg en = 0;                    // comparison enable (reset sync/async not specified: masked while a reset is taking effect)

    task automatic cmp;
        begin
            if (en) begin
                samples = samples + 1;
                if (o_ref !== o_dut) begin
                    errors = errors + 1;
                    if (shown < 10) begin
                        shown = shown + 1;
                        $display("MISMATCH t=%0t rst=%b : ref clk_out7=%b dut=%b", $time, rst, o_ref, o_dut);
                    end
                end
            end
        end
    endtask

    reg prev_rst = 1;
    // One cycle, called at P+3. Samples every time unit except the clock edge instants:
    // P+4, P+7..P+9, then (next posedge) P'+2. Returns at P'+3. (never within 1 unit after a clock edge)
    task automatic cyc(input rs);
        begin
            if (prev_rst === 1'b1 && rs === 1'b0) en = 0;   // reset assertion: mask until a posedge+negedge saw it
            rst = rs;
            #1; cmp;                          // P+4
            #3; cmp;                          // P+7   (>= 2 units after the negedge: tolerates `<= #1` register delays)
            #1; cmp;                          // P+8
            #1; cmp;                          // P+9
            @(posedge clk);
            #1; if (rs === 1'b0) en = 1;      // after the first edge seeing the reset (negedge P+5 saw it already)
            #1; cmp;                          // P'+2 (>= 2 units after the posedge)
            #1;                               // P'+3
            prev_rst = rs;
        end
    endtask

    task automatic run(input integer n);
        integer k;
        begin for (k = 0; k < n; k = k + 1) cyc(1); end
    endtask

    integer i, j, m;
    reg [31:0] r;
    initial begin
        rst = 1;
        #1 rst = 0;                   // falling edge at t=1
        // held through posedge 5, negedge 10, posedge 15
        #16;                          // t=17
        en = 1;
        #1;                           // t=18 = P+3 (P=15)
        prev_rst = 0;
        cyc(0);
        cyc(1);
        run(30);
        // reset asserted at every phase of the mod-7 counter (and thus of both half-cycles), several durations
        for (m = 0; m < 14; m = m + 1) begin
            run(7 * 4 + (m % 7));
            for (j = 0; j < 1 + (m % 3); j = j + 1) cyc(0);
            run(1 + (m / 3));
        end
        // long free run
        run(7 * 600);
        // random resets
        for (i = 0; i < 3000; i = i + 1) begin
            r = $urandom;
            if (r[6:0] == 0) begin
                for (j = 0; j < 1 + r[8:7]; j = j + 1) cyc(0);
            end else run(1 + r[3:2] + r[5:4]);
        end
        run(7 * 40);
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
        $display("Simulation finished at %0d", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
