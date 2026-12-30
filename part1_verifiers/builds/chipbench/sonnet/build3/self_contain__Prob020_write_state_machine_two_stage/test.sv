`timescale 1ns/1ps
// Testbench: five-state Moore FSM (flag = 1 in S4), ASYNCHRONOUS active-low reset (stated in the prompt).
// flag is a function of the current state only, so it is compared at every 1 ns sample, including right after
// reset pulses that never span a clock edge (a synchronous-reset design would ignore them).
module tb;
    reg  clk = 0;
    always #5 clk = ~clk;       // posedge at 5, 15, ...

    reg  rst, data;
    wire flag_ref, flag_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (flag_ref !== flag_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b data=%b exp flag=%b got %b", $time, rst, data, flag_ref, flag_dut);
                end
            end
        end
    end

    task step(input d);                    // data for the next rising edge, move to the following posedge+2
        begin data = d; @(posedge clk); #2; end
    endtask

    task step_late(input d);               // data only correct after the falling edge (changes at +7)
        begin data = ~d; #5; data = d; @(posedge clk); #2; end
    endtask

    // asynchronous reset pulse, called at posedge+2: starts a ns later, lasts h ns (never released on a clock edge)
    task pulse(input integer a, input integer h);
        integer hh;
        begin
            hh = h;
            if (((2 + a + hh) % 10) == 0) hh = hh + 1;
            if (((2 + a) % 10) == 0) begin #(a + 1); end else #(a);
            rst = 0;
            #(hh);
            rst = 1;
            // return to posedge+2
            @(posedge clk); #2;
        end
    endtask

    integer i, k;
    reg [31:0] lf;
    initial begin
        rst = 1; data = 0;
        #1 rst = 0;
        repeat (3) @(posedge clk);
        #2 rst = 1;
        chk = 1;
        #1;
        @(posedge clk); #2;

        // ---- directed: walk S0..S4 and onwards ----
        step(0); step(0);                  // stay S0
        step(1); step(0); step(0);         // S1 (hold on 0)
        step(1); step(0);                  // S2
        step(1); step(0); step(0);         // S3
        step(1);                           // S4  -> flag
        step(0);                           // S4 --0--> S0
        step(0);
        step(1); step(1); step(1); step(1); // S1 S2 S3 S4
        step(1);                           // S4 --1--> S1
        step(1); step(1); step(1);         // S2 S3 S4
        step(1);                           // S1
        step(1); step(1); step(1);         // S4
        step(1); step(0); step(1);         // S1, S1, S2
        step(0); step(0);
        step(1); step(1);                  // S4
        step(0); step(0); step(0);

        // ---- async resets from each state, at each offset ----
        for (k = 0; k < 5; k = k + 1) begin
            for (i = 0; i < 4 + k; i = i + 1) step(1);     // go to state k..: 4+k ones
            step(0);
            pulse(1, 2);
            step(1); step(0);
            // reset in each phase of the cycle
            for (i = 0; i < 4; i = i + 1) step(1);
            pulse(3 + k, 1 + k);
            for (i = 0; i < 4; i = i + 1) step(1);
            pulse(7, 3);
            for (i = 0; i < 3; i = i + 1) step(1);
            step(0);
        end
        // reset held across several edges (with data toggling)
        for (i = 0; i < 4; i = i + 1) step(1);
        rst = 0; #1;
        repeat (5) begin data = $urandom; @(posedge clk); #2; end
        #3 rst = 1; #1;
        @(posedge clk); #2;
        for (i = 0; i < 4; i = i + 1) step(1);
        step(0);
        // reset exactly while flag==1 : flag must drop immediately
        for (i = 0; i < 4; i = i + 1) step(1);
        pulse(1, 1);
        for (i = 0; i < 4; i = i + 1) step(1);
        pulse(8, 1);
        step(0);

        // ---- random ----
        lf = 32'h5EED_1234;
        for (k = 0; k < 6; k = k + 1) begin
            for (i = 0; i < 800; i = i + 1) begin
                lf = {lf[30:0], lf[31] ^ lf[21] ^ lf[1] ^ lf[0]};
                if (k % 3 == 0)      step(lf[7]);
                else if (k % 3 == 1) step(lf[7] | lf[9] | lf[11]);
                else                 step_late(lf[7] | lf[9]);
                if (lf[22:14] == 9'd5) pulse(1 + lf[3:0] % 9 + (lf[3:0] % 9 >= 4 ? 1 : 0), 1 + lf[5:4] * 4);
                if (lf[22:14] == 9'd6) begin     // multi-edge reset
                    rst = 0; repeat (1 + lf[2:1]) begin data = lf[8]; @(posedge clk); #2; end
                    #3 rst = 1; #1; @(posedge clk); #2;
                end
            end
        end
        repeat (4) step(0);
        #20;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
