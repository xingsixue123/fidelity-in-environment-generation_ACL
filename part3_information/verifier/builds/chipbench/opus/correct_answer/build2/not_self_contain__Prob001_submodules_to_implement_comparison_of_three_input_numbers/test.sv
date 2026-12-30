`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// a/b/c change right after every negedge; d compared 1 ps before every clock edge.
// Asynchronous active-low reset: asserted at t=1, mid-run at off-edge times (posedge+2), and as a
// short pulse covering no clock edge. d must be 0 while rst_n is low and until the 2nd rising edge
// after release (checked exactly; inputs are non-zero during some reset phases).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [7:0] a, b, c;
    wire  [7:0] d_ref, d_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_d = 0, errt_d = 0;
    integer seed = 12345;

    task automatic check();
        samples++;
        if (d_ref !== d_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_d == 0) errt_d = $time;
            err_d++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    function automatic [7:0] rv();
        case ($unsigned($random(seed)) % 8)
            0: rv = 8'd0;
            1: rv = 8'd255;
            2: rv = 8'd1;
            3: rv = 8'd128;
            default: rv = $random(seed);
        endcase
    endfunction

    task automatic new_inputs();
        @(negedge clk);
        a = rv(); b = rv(); c = rv();
        case ($unsigned($random(seed)) % 6)
            0: b = a;
            1: c = a;
            2: c = b;
            3: begin a = $random(seed); b = a + 1; c = a + 2; end
            default: ;
        endcase
    endtask

    initial begin
        rst_n = 1'b1; a = 8'd0; b = 8'd0; c = 8'd0;
        #1 rst_n = 1'b0;                                  // asynchronous reset from the start
        @(negedge clk); a = 8'd7; b = 8'd9; c = 8'd8;
        @(negedge clk); rst_n = 1'b1; a = 8'd3; b = 8'd2; c = 8'd1;
        @(negedge clk); a = 8'd200; b = 8'd100; c = 8'd150;
        repeat (60) new_inputs();
        // asynchronous reset asserted between clock edges (posedge+2), inputs keep changing (non-zero)
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (3) new_inputs();
        rst_n = 1'b1;
        repeat (30) new_inputs();
        // reset with inputs held at zero
        @(posedge clk); #3 rst_n = 1'b0; a = 8'd0; b = 8'd0; c = 8'd0;
        @(negedge clk); @(negedge clk); rst_n = 1'b1; a = 8'd55; b = 8'd66; c = 8'd77;
        repeat (30) new_inputs();
        // short reset pulse that does not overlap any clock edge
        @(posedge clk); #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        repeat (30) new_inputs();
        // short pulse in the low clock phase
        @(negedge clk); a = 8'd90; b = 8'd91; c = 8'd92; #1 rst_n = 1'b0; #2 rst_n = 1'b1;
        repeat (30) new_inputs();
        // reset released right before a posedge (release at posedge-2)
        @(posedge clk); #2 rst_n = 1'b0;
        @(negedge clk); a = 8'd10; b = 8'd11; c = 8'd12;
        @(negedge clk); #3 rst_n = 1'b1;
        repeat (200) new_inputs();
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "d", err_d, errt_d);
        else $display("Hint: Output '%s' has no mismatches.", "d");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
