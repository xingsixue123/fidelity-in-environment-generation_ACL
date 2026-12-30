module RefModule(input clk,rst,signed_div_i,input [31:0] opdata1_i,opdata2_i,
    input start_i,annul_i,output logic [63:0] result_o,output logic ready_o);
    logic busy,zero_divide;
    logic [5:0] elapsed;
    logic [31:0] dividend_mag,divisor_mag;
    logic quotient_negative,remainder_negative;
    wire [63:0] magnitude_result=(divisor_mag==0)?64'd0:{dividend_mag%divisor_mag,dividend_mag/divisor_mag};
    always @(posedge clk) begin
        if (rst) begin
            busy<=0; ready_o<=0; result_o<=0; elapsed<=0; zero_divide<=0;
            dividend_mag<=0; divisor_mag<=0; quotient_negative<=0; remainder_negative<=0;
        end else if (annul_i) begin
            busy<=0; ready_o<=0; result_o<=0; elapsed<=0;
        end else if (busy) begin
            if (zero_divide) begin
                if (elapsed==1) begin
                    busy<=0;
                    if (start_i) begin ready_o<=1; result_o<=0; end
                    else begin ready_o<=0; result_o<=0; end
                end else elapsed<=elapsed+1;
            end else begin
                if (elapsed==32) begin
                    quotient_negative<=signed_div_i&&(opdata1_i[31]^opdata2_i[31]);
                    remainder_negative<=signed_div_i&&opdata1_i[31];
                end
                if (elapsed==33) begin
                    busy<=0;
                    if (start_i) begin
                        ready_o<=1;
                        result_o<={remainder_negative?(~magnitude_result[63:32]+1'b1):magnitude_result[63:32],
                                    quotient_negative?(~magnitude_result[31:0]+1'b1):magnitude_result[31:0]};
                    end else begin ready_o<=0; result_o<=0; end
                end else elapsed<=elapsed+1;
            end
        end else if (ready_o) begin
            if (!start_i) begin ready_o<=0; result_o<=0; end
        end else if (start_i) begin
            busy<=1; elapsed<=0; ready_o<=0; result_o<=0;
            zero_divide<=(opdata2_i==0);
            dividend_mag<=(signed_div_i&&opdata1_i[31])?(~opdata1_i+1'b1):opdata1_i;
            divisor_mag<=(signed_div_i&&opdata2_i[31])?(~opdata2_i+1'b1):opdata2_i;
        end else begin ready_o<=0; result_o<=0; end
    end
endmodule
