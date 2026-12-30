`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic [7:0] A,
    output logic [7:0] B,
    output logic vld_in,
    input wire [15:0] lcm_out,
    input wire [7:0] mcd_out,
    input wire vld_out
);
    initial begin
        rst_n <= 0; A <= 0; B <= 0; vld_in <= 0; @(posedge clk); #1 rst_n <= 1;
        begin : lcm_tests
            integer k; reg [7:0] aa, bb;
            for (k=0; k<45; k=k+1) begin
                if (k==0) begin aa=0; bb=9; end else if (k==1) begin aa=8; bb=0; end
                else if (k==2) begin aa=12; bb=18; end else begin aa=$urandom & 255; bb=$urandom & 255; if(aa==0 && bb==0) aa=1; end
                @(posedge clk); A <= aa; B <= bb; vld_in <= 1; @(posedge clk); vld_in <= 0;
                wait (vld_out == 1'b1); @(posedge clk);
            end
        end
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst_n;
     logic [7:0] A;
     logic [7:0] B;
     logic vld_in;
     wire [15:0] lcm_out_ref;
     wire [15:0] lcm_out_dut;
     wire [7:0] mcd_out_ref;
     wire [7:0] mcd_out_dut;
     wire vld_out_ref;
     wire vld_out_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (lcm_out_ref === lcm_out_dut) && (mcd_out_ref === mcd_out_dut) && (vld_out_ref === vld_out_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in)
    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_ref),
        .mcd_out(mcd_out_ref),
        .vld_out(vld_out_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .A(A),
        .B(B),
        .vld_in(vld_in),
        .lcm_out(lcm_out_dut),
        .mcd_out(mcd_out_dut),
        .vld_out(vld_out_dut)
    );

    always @(posedge clk, negedge clk, negedge rst_n) begin
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #700000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
