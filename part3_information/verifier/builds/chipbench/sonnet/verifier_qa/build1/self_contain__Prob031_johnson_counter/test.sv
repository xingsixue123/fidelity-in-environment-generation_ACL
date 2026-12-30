// Testbench for the 4-bit Johnson counter (async active-low reset)
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg        rst_n;
    wire [3:0] Q_ref, Q_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .Q(Q_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .Q(Q_dut));

    localparam W = 4;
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
            if (differs(Q_ref, Q_dut, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b Q ref=%b dut=%b", $time, rst_n, Q_ref, Q_dut);
            end
        end
    endtask

    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    // inputs change at posedge+10; asynchronous reset events at posedge+40 / +60
    task automatic cyc;     begin @(posedge clk); #10; end endtask
    task automatic rst_on;  begin #30 rst_n = 0; end endtask     // call right after cyc  (posedge+40)
    task automatic rst_off; begin #30 rst_n = 1; end endtask     // call right after cyc  (posedge+40)

    integer k, n;
    initial begin
        rst_n = 1;
        #5 rst_n = 0;                    // reset asserted at start-up (before the first edge)
        repeat (3) cyc;
        rst_off;                         // release between edges
        repeat (40) cyc;                 // five full 8-state cycles
        // asynchronous reset mid-run, held for several edges
        cyc; rst_on;
        repeat (3) cyc;
        rst_off;
        repeat (11) cyc;
        // reset pulse that does not span any clock edge (posedge+40 .. posedge+60)
        cyc; rst_on; #20 rst_n = 1;
        repeat (10) cyc;
        // reset pulses of every phase of the counter
        for (k = 0; k < 10; k = k + 1) begin
            for (n = 0; n < 1 + (k % 8); n = n + 1) cyc;
            rst_on;
            if (k % 2) begin cyc; end    // one edge inside reset, odd k only
            #20 rst_n = 1;
            repeat (3) cyc;
        end
        // reset released exactly one half cycle later and at different phases
        cyc; rst_on; repeat (2) cyc; #10 rst_n = 1;
        repeat (30) cyc;
        // reset asserted/ released mid-low phase (negedge region)
        @(negedge clk); #20 rst_n = 0; #10 rst_n = 1;
        repeat (20) cyc;
        repeat (3) cyc;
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
