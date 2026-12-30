module RefModule(input logic clk,rst,signed_div_i,input logic [31:0] opdata1_i,opdata2_i,input logic start_i,annul_i,output wire [63:0] result_o,output logic ready_o);
    logic busy;logic [5:0] elapsed;logic [63:0] saved_result;logic divide_zero;
    wire [31:0] dividend_mag=(signed_div_i&&opdata1_i[31])?(~opdata1_i+1'b1):opdata1_i;
    wire [31:0] divisor_mag=(signed_div_i&&opdata2_i[31])?(~opdata2_i+1'b1):opdata2_i;
    wire [31:0] quotient_mag=(opdata2_i==0)?0:(dividend_mag/divisor_mag);
    wire [31:0] remainder_mag=(opdata2_i==0)?0:(dividend_mag%divisor_mag);
    wire [31:0] signed_quotient=(signed_div_i&&(opdata1_i[31]^opdata2_i[31]))?(~quotient_mag+1'b1):quotient_mag;
    wire [31:0] signed_remainder=(signed_div_i&&opdata1_i[31])?(~remainder_mag+1'b1):remainder_mag;
    assign result_o=ready_o?saved_result:64'd0;
    always_ff @(posedge clk)begin
        if(rst)begin busy<=0;elapsed<=0;saved_result<=0;ready_o<=0;divide_zero<=0;end
        else if(annul_i)begin busy<=0;ready_o<=0;saved_result<=0;elapsed<=0;end
        else if(ready_o)begin if(!start_i)begin ready_o<=0;saved_result<=0;end end
        else if(busy)begin
            if((divide_zero&&elapsed==1)||(!divide_zero&&elapsed==33))begin
                busy<=0;
                if(start_i)begin ready_o<=1;if(divide_zero)saved_result<=0;end
                else begin ready_o<=0;saved_result<=0;end
            end else elapsed<=elapsed+1'b1;
        end else if(start_i)begin
            busy<=1;elapsed<=0;ready_o<=0;divide_zero<=(opdata2_i==0);saved_result<={signed_remainder,signed_quotient};
        end else saved_result<=0;
    end
endmodule
