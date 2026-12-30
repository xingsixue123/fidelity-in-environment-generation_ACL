module RefModule(input clk,rst_n,input [3:0] mul_a,mul_b,output reg [7:0] mul_out);
    reg [7:0] product_stage;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin product_stage<=0;mul_out<=0;end
        else begin product_stage<=mul_a*mul_b;mul_out<=product_stage;end
    end
endmodule
