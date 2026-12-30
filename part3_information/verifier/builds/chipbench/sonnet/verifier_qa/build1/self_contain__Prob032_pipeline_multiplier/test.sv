// Testbench for the 2-stage pipelined 4x4 multiplier (async active-low reset).
// mul_a / mul_b are held at 0 for the whole time reset is active (internal stage registers are not graded).
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg        rst_n;
    reg  [3:0] mul_a, mul_b;
    wire [7:0] y_ref, y_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(y_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(y_dut));

    localparam W = 8;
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
            if (differs(y_ref, y_dut, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b a=%0d b=%0d mul_out ref=%0d dut=%0d", $time, rst_n, mul_a, mul_b, y_ref, y_dut);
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

    task automatic cyc;     begin @(posedge clk); #10; end endtask
    task automatic rst_on;  begin #30 rst_n = 0; end endtask
    task automatic rst_off; begin #30 rst_n = 1; end endtask

    // mid-run reset: operands go to 0 at posedge+10, reset asserted at posedge+40 (asynchronously),
    // held for n edges with operands 0, released at posedge+40; operands stay 0 until the next cycle
    task automatic do_reset(input integer n);
        begin
            mul_a = 0; mul_b = 0;
            rst_on;
            repeat (n) cyc;
            rst_off;
        end
    endtask

    integer i, j;
    initial begin
        rst_n = 1; mul_a = 0; mul_b = 0;
        #5 rst_n = 0;
        repeat (3) cyc;
        rst_off;
        cyc;                              // first edge after release has already happened, operands still 0
        // exhaustive, one new operand pair per clock (back-to-back pipeline)
        for (i = 0; i < 16; i = i + 1)
            for (j = 0; j < 16; j = j + 1) begin
                mul_a = i; mul_b = j; cyc;
            end
        // operands held for several cycles
        repeat (3) begin mul_a = 4'd15; mul_b = 4'd15; cyc; cyc; cyc; end
        mul_a = 4'd7; mul_b = 4'd9; repeat (5) cyc;
        // reset while the pipeline is full and mul_out is non-zero
        mul_a = 4'd13; mul_b = 4'd11; cyc; cyc; cyc;
        do_reset(3);
        mul_a = 4'd5; mul_b = 4'd6;
        repeat (6) cyc;
        // random back-to-back traffic with occasional mid-run resets
        repeat (6) begin
            repeat (150) begin
                cyc;
                mul_a = $urandom; mul_b = $urandom;
                if ($urandom % 8 == 0) begin mul_a = 0; end
                if ($urandom % 8 == 0) begin mul_b = 4'd15; mul_a = 4'd15; end
            end
            cyc;
            mul_a = 4'd12; mul_b = 4'd14;      // make sure mul_out is non-zero when reset hits
            cyc; cyc;
            do_reset(3 + ($urandom % 3));
            repeat (3) cyc;
        end
        repeat (5) cyc;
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
