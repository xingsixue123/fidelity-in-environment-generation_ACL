`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, vld_in;
    reg [7:0] A, B;
    wire [15:0] lcm_out_ref, lcm_out_dut;
    wire [7:0] mcd_out_ref, mcd_out_dut;
    wire vld_out_ref, vld_out_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
        .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
        .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (vld_out_ref !== vld_out_dut) errors = errors + 1;
            if (!((^lcm_out_ref) === 1'bx) && vld_out_ref && (lcm_out_ref !== lcm_out_dut)) errors = errors + 1;
            if (!((^mcd_out_ref) === 1'bx) && vld_out_ref && (mcd_out_ref !== mcd_out_dut)) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    task automatic request(input [7:0] aa, input [7:0] bb, input integer cyc);
        begin
            @(negedge clk);
            A = aa; B = bb; vld_in = 1'b1;
            @(posedge clk);
            @(negedge clk) vld_in = 1'b0;
            repeat (cyc) @(posedge clk);
        end
    endtask

    initial begin
        rst_n = 1'b0; vld_in = 1'b0; A = 8'd0; B = 8'd0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        request(8'd12, 8'd8, 8);
        request(8'd7, 8'd7, 4);
        request(8'd100, 8'd75, 30);

        @(negedge clk);
        A = 8'd255; B = 8'd1; vld_in = 1'b1;
        @(posedge clk);
        @(negedge clk) vld_in = 1'b1;
        for (i = 0; i < 200; i = i + 1) begin
            @(negedge clk);
            A = ($urandom % 3 == 0) ? 8'd0 : $urandom;
            B = ($urandom % 3 == 0) ? 8'd0 : $urandom;
            vld_in = 1'b1;
        end
        @(negedge clk) vld_in = 1'b0;
        repeat (120) @(posedge clk);

        request(8'd17, 8'd5, 20);
        request(8'd128, 8'd64, 10);
        request(8'd3, 8'd2, 5);

        for (i = 0; i < 400; i = i + 1) begin
            @(negedge clk);
            vld_in = (($urandom % 4) == 0);
            A = $urandom | 8'd1;
            B = $urandom | 8'd1;
            if (i % 25 == 0) vld_in = 1'b1;
        end
        @(negedge clk) vld_in = 1'b0;
        repeat (20) @(posedge clk);
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (20) @(posedge clk);
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
