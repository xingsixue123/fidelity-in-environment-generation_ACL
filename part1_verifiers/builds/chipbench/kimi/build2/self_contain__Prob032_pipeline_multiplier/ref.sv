module RefModule(input logic clk,rst_n,input logic [3:0] mul_a,mul_b,output logic [7:0] mul_out);
    logic [7:0] product_stage;
    always_ff @(posedge clk or negedge rst_n)begin if(!rst_n)begin product_stage<=0;mul_out<=0;end else begin product_stage<=mul_a*mul_b;mul_out<=product_stage;end end
endmodule
