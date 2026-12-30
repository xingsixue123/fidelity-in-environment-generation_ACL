module RefModule #(parameter DATA_W=8)(input clk,rst_n,input [DATA_W-1:0] A,B,input vld_in,
    output logic [2*DATA_W-1:0] lcm_out,output logic [DATA_W-1:0] mcd_out,output logic vld_out);
    logic[DATA_W-1:0] x,y;logic[2*DATA_W-1:0] product;logic busy,finish;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin lcm_out<=0;mcd_out<=0;vld_out<=0;x<=0;y<=0;product<=0;busy<=0;finish<=0;end
        else begin
            vld_out<=0;
            if(finish)begin mcd_out<=x;lcm_out<=(x==0)?0:product/x;vld_out<=1;finish<=0;end
            else if(busy)begin
                if(x==y)begin busy<=0;finish<=1;end
                else if(x==0||y==0)begin x<=x|y;busy<=0;finish<=1;end
                else if(x>y)x<=x-y;else y<=y-x;
            end else if(vld_in)begin x<=A;y<=B;product<=A*B;busy<=1;end
        end
    end
endmodule
