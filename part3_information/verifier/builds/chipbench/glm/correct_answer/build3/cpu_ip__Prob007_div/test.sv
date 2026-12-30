`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst,
    output logic signed_div_i,
    output logic [31:0] opdata1_i,
    output logic [31:0] opdata2_i,
    output logic start_i,
    output logic annul_i,
    input wire [63:0] result_o,
    input wire ready_o
);
    initial begin
        rst <= 1; signed_div_i <= 0; opdata1_i <= 0; opdata2_i <= 0; start_i <= 0; annul_i <= 0;
        @(posedge clk); #1 rst <= 0;
        begin : division_tests
            integer k; reg [31:0] aa, bb; reg sg;
            for (k=0; k<45; k=k+1) begin
                sg = (k & 1);
                if (k==0) begin aa=32'h80000000; bb=32'd3; end
                else if (k==1) begin aa=32'd100; bb=32'd0; end
                else if (k==2) begin aa=32'd0; bb=32'd7; end
                else if (k==3) begin aa=32'hffffffff; bb=32'h80000000; end
                else begin aa=$urandom; bb=$urandom; if(bb==0) bb=1; end
                @(posedge clk); signed_div_i <= sg; opdata1_i <= aa; opdata2_i <= bb; start_i <= 1;
                if (k==8) begin @(posedge clk); annul_i <= 1; @(posedge clk); annul_i <= 0; start_i <= 0; @(posedge clk); end
                else begin wait (ready_o == 1'b1); @(posedge clk); end
                start_i <= 0; @(posedge clk);
            end
        end
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst;
     logic signed_div_i;
     logic [31:0] opdata1_i;
     logic [31:0] opdata2_i;
     logic start_i;
     logic annul_i;
     wire [63:0] result_o_ref;
     wire [63:0] result_o_dut;
     wire ready_o_ref;
     wire ready_o_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (result_o_ref === result_o_dut) && (ready_o_ref === ready_o_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i)
    );

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_ref),
        .ready_o(ready_o_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .signed_div_i(signed_div_i),
        .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i),
        .start_i(start_i),
        .annul_i(annul_i),
        .result_o(result_o_dut),
        .ready_o(ready_o_dut)
    );

    always @(posedge clk, negedge clk, negedge rst) begin
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #900000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
