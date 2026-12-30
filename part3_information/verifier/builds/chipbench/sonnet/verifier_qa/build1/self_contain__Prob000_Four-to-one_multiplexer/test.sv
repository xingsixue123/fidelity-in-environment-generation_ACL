// Testbench for the 4-to-1 multiplexer (combinational)
module tb;
    // ---------------- clock: period 100, posedge at 50+100k ----------------
    reg clk = 0;
    always #50 clk = ~clk;

    // ---------------- DUT / reference signals ----------------
    reg  [1:0] d0, d1, d2, d3, sel;
    wire [1:0] y_ref, y_dut;

    RefModule ref_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(y_ref));
    TopModule dut_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(y_dut));

    // ---------------- comparison ----------------
    localparam W = 2;
    integer errors  = 0;
    integer samples = 0;

    // bit i is checked when care[i]=1 and the reference bit is not X (an X in the reference matches anything);
    // a Z in the reference must be matched by Z.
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
            if (differs(y_ref, y_dut, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t sel=%b d=%b%b%b%b ref=%b dut=%b", $time, sel, d3, d2, d1, d0, y_ref, y_dut);
            end
        end
    endtask

    // Sampling points per clock cycle (posedge at 50+100k): 20 after posedge, 20 after negedge, 10 before posedge.
    initial begin
        #40 check;                       // just before the first posedge
        forever begin
            #30 check;                   // posedge + 20
            #50 check;                   // negedge + 20
            #20 check;                   // next posedge - 10
        end
    end

    // ---------------- stimulus (inputs change 10 after posedge) ----------------
    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask

    integer k;
    initial begin
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00; sel = 2'b00;
        // the example constants for every select value
        for (k = 0; k < 4; k = k + 1) begin
            tick; sel = k[1:0];
        end
        // exhaustive over all inputs
        for (k = 0; k < 1024; k = k + 1) begin
            tick;
            {sel, d3, d2, d1, d0} = k[9:0];
        end
        // random
        repeat (500) begin
            tick;
            d0 = $urandom; d1 = $urandom; d2 = $urandom; d3 = $urandom; sel = $urandom;
        end
        tick; tick; tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    // watchdog (never reached in a normal run)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
