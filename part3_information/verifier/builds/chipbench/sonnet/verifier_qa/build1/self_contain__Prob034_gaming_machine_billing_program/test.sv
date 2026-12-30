// Testbench for the gaming machine billing unit (async active-low reset)
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg        rst_n;
    reg  [9:0] money;
    reg        set, boost;
    wire [9:0] rem_ref, rem_dut;
    wire       y_ref, y_dut, r_ref, r_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(rem_ref), .yellow(y_ref), .red(r_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(rem_dut), .yellow(y_dut), .red(r_dut));

    localparam W = 12;
    integer errors  = 0;
    integer samples = 0;

    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < W; i = i + 1)
                if (care[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        begin
            samples = samples + 1;
            if (differs({rem_ref, y_ref, r_ref}, {rem_dut, y_dut, r_dut}, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b set=%b money=%0d boost=%b remain ref=%0d dut=%0d yellow ref=%b dut=%b red ref=%b dut=%b",
                             $time, rst_n, set, money, boost, rem_ref, rem_dut, y_ref, y_dut, r_ref, r_dut);
            end
        end
    endtask

    // samples per cycle (posedge at 50+100k): posedge-10, posedge+20, negedge+20
    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    // inputs change at posedge+10; asynchronous reset events at posedge+40 (call right after cyc)
    task automatic cyc;     begin @(posedge clk); #10; end endtask
    task automatic rst_on;  begin #30 rst_n = 0; end endtask
    task automatic rst_off; begin #30 rst_n = 1; end endtask

    task automatic charge(input [9:0] m);      // one charging cycle
        begin set = 1; money = m; cyc; set = 0; end
    endtask

    integer k, n, run, ps, pb;
    initial begin
        rst_n = 1; set = 0; boost = 0; money = 0;
        #5 rst_n = 0;
        set = 1; money = 10'd77; boost = 1;       // no effect while reset is active
        repeat (3) cyc;
        set = 0; boost = 0;
        rst_off;
        repeat (4) cyc;                           // idle at zero: red=1, yellow=0 (normal mode)
        boost = 1; repeat (3) cyc; boost = 0; repeat (2) cyc;
        // charge 13 and run down to zero in normal mode (yellow window 9..1, red at 0)
        charge(10'd13); repeat (18) cyc;
        // charge 13 and run down in boost mode (odd amount: remain stops at 1, red from remain < 2)
        boost = 1; charge(10'd13); repeat (10) cyc;
        // charge 12 in boost mode (even amount, reaches 0)
        charge(10'd12); repeat (10) cyc;
        // boost toggling while draining
        charge(10'd30);
        for (k = 0; k < 24; k = k + 1) begin boost = k[0] ^ k[2]; cyc; end
        boost = 0; repeat (20) cyc;
        // every small balance 0..12 in both modes (the thresholds of yellow/red, the hold rule at remain = 1 in boost)
        for (k = 0; k < 13; k = k + 1) begin
            boost = 0; charge(10'd1000); repeat (1) cyc;                // big balance
            boost = 1; repeat (3) cyc;
            rst_on; #20 rst_n = 1;                                      // glitch reset to start from 0
            cyc;
            boost = k[0];
            charge(k); boost = ($urandom % 2); cyc; boost = 0; cyc; boost = 1; cyc; boost = 0; repeat (6) cyc;
        end
        // charging while balance remains, set held for several cycles, set with money 0
        boost = 0;
        set = 1; money = 10'd5; repeat (4) cyc;
        money = 10'd0; repeat (3) cyc;
        set = 0; repeat (6) cyc;
        boost = 1; set = 1; money = 10'd1; repeat (3) cyc; set = 0; repeat (6) cyc;
        // overflow of the 10-bit balance: wraps modulo 1024
        rst_on; #20 rst_n = 1; cyc; boost = 0;
        charge(10'd1000); charge(10'd1000); cyc; cyc; charge(10'd1023); charge(10'd1); cyc;
        charge(10'd1023); charge(10'd1023); boost = 1; cyc; cyc; boost = 0;
        charge(10'd512); charge(10'd512); cyc; charge(10'd1022); charge(10'd2); cyc; cyc;
        // asynchronous reset mid-run at all kinds of balances
        for (k = 0; k < 20; k = k + 1) begin
            boost = k[1];
            charge(($urandom % 3 == 0) ? ($urandom % 1024) : ($urandom % 16));
            repeat (1 + (k % 6)) cyc;
            rst_on;
            case (k % 4)
                0: begin #20 rst_n = 1; end
                1: begin cyc; rst_off; end
                2: begin cyc; cyc; cyc; rst_off; end
                3: begin cyc; #20 rst_n = 1; end
            endcase
            repeat (3) cyc;
        end
        // random traffic: various set densities, money sizes and boost persistence
        for (run = 0; run < 12; run = run + 1) begin
            ps = (run % 4 == 0) ? 3 : (run % 4 == 1) ? 6 : (run % 4 == 2) ? 12 : 25;
            pb = (run % 3 == 0) ? 2 : (run % 3 == 1) ? 6 : 16;
            for (k = 0; k < 150; k = k + 1) begin
                set   = ($urandom % ps) == 0;
                if ($urandom % pb == 0) boost = ~boost;
                case ($urandom % 4)
                    0: money = $urandom % 4;
                    1: money = $urandom % 16;
                    2: money = $urandom % 64;
                    3: money = $urandom;
                endcase
                cyc;
                if ($urandom % 120 == 0) begin
                    rst_on; repeat ($urandom % 3) cyc; rst_off; cyc;
                end
            end
        end
        set = 0;
        repeat (10) cyc;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
