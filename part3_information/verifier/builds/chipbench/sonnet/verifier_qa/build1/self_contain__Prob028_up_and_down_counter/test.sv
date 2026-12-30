// Testbench for the decimal up/down counter with registered zero flag (async active-low reset)
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg        rst_n;
    reg        mode;
    wire [3:0] num_ref, num_dut;
    wire       zero_ref, zero_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_ref), .zero(zero_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_dut), .zero(zero_dut));

    localparam W = 5;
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
            if (differs({num_ref, zero_ref}, {num_dut, zero_dut}, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b mode=%b number ref=%0d dut=%0d zero ref=%b dut=%b",
                             $time, rst_n, mode, num_ref, num_dut, zero_ref, zero_dut);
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

    integer k, n, run;
    initial begin
        rst_n = 1; mode = 1;
        #5 rst_n = 0;
        repeat (3) cyc;
        rst_off;                         // released between edges
        repeat (35) cyc;                 // counting up through several wraps
        mode = 0; repeat (35) cyc;       // counting down through several wraps
        mode = 1; repeat (12) cyc;
        // direction changes at the boundaries (9 -> 8, 0 -> 1) and every cycle
        for (k = 0; k < 30; k = k + 1) begin mode = k[0]; cyc; end
        for (k = 0; k < 40; k = k + 1) begin mode = k[1]; cyc; end
        // asynchronous reset mid-run, at all counter values, both directions
        for (k = 0; k < 24; k = k + 1) begin
            mode = k[0] ^ k[3];
            for (n = 0; n < 1 + (k % 11); n = n + 1) cyc;
            rst_on;
            case (k % 4)
                0: begin #20 rst_n = 1; end                    // pulse spanning no clock edge
                1: begin cyc; rst_off; end                     // one edge inside reset
                2: begin cyc; cyc; cyc; rst_off; end
                3: begin cyc; #20 rst_n = 1; end               // released shortly after an edge
            endcase
            repeat (3) cyc;
        end
        // random mode traffic with persistence, occasional resets
        for (run = 0; run < 60; run = run + 1) begin
            n = 1 + ($urandom % 14);
            mode = $urandom;
            repeat (n) cyc;
            if ($urandom % 9 == 0) begin
                rst_on; repeat ($urandom % 3) cyc; rst_off; cyc;
            end
        end
        for (k = 0; k < 150; k = k + 1) begin mode = $urandom; cyc; end
        // mode toggling while reset is active has no effect
        rst_on; mode = 1; cyc; mode = 0; cyc; mode = 1; cyc; rst_off;
        repeat (12) cyc;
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
