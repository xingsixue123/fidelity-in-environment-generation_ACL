module RefModule(input logic clk,rst,signed_div_i,input logic [31:0] opdata1_i,opdata2_i,
    input logic start_i,annul_i,output logic [63:0] result_o,output logic ready_o);
    logic busy;logic [5:0] count;logic [31:0] a,b,divisor;logic signed_mode,neg_a,neg_b;logic [63:0] saved;
    wire [31:0] qmag=a/b;wire [31:0] rmag=a%b;
    always_ff @(posedge clk) begin
        if(rst)begin busy<=0;ready_o<=0;saved<=0;count<=0;a<=0;b<=0;divisor<=0;signed_mode<=0;neg_a<=0;neg_b<=0;end
        else if(annul_i)begin busy<=0;ready_o<=0;saved<=0;count<=0;end
        else if(ready_o)begin if(!start_i)begin ready_o<=0;saved<=0;end end
        else if(!busy)begin
            ready_o<=0;saved<=0;
            if(start_i)begin
                busy<=1;count<=0;signed_mode<=signed_div_i;neg_a<=signed_div_i&&opdata1_i[31];neg_b<=signed_div_i&&opdata2_i[31];
                a<=(signed_div_i&&opdata1_i[31])?(~opdata1_i+1'b1):opdata1_i;
                b<=(signed_div_i&&opdata2_i[31])?(~opdata2_i+1'b1):opdata2_i;divisor<=opdata2_i;
            end
        end else begin
            if(count==((divisor==0)?6'd1:6'd33))begin
                busy<=0;count<=0;
                if(start_i)begin
                    ready_o<=1;
                    if(divisor==0)saved<=0;
                    else saved<={neg_a?(~rmag+1'b1):rmag,(neg_a^neg_b)?(~qmag+1'b1):qmag};
                end else begin ready_o<=0;saved<=0;end
            end else count<=count+1'b1;
        end
    end
    always_comb result_o=ready_o?saved:64'b0;
endmodule
