module RefModule(input logic clk,rst_n,input logic [7:0] A,B,input logic vld_in,output logic [15:0] lcm_out,output logic [7:0] mcd_out,output logic vld_out);
    logic [7:0] work_a,work_b,original_a,original_b;logic busy,finish;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin lcm_out<=0;mcd_out<=0;vld_out<=0;work_a<=0;work_b<=0;original_a<=0;original_b<=0;busy<=0;finish<=0;end
        else begin
            vld_out<=0;
            if(finish)begin
                mcd_out<=work_a;lcm_out<=(work_a==0)?0:((original_a*original_b)/work_a);vld_out<=1;finish<=0;
            end else if(busy)begin
                if(work_a>work_b)work_a<=work_a-work_b;
                else if(work_b>work_a)work_b<=work_b-work_a;
                else begin busy<=0;finish<=1;end
            end else if(vld_in)begin
                original_a<=A;original_b<=B;busy<=1;
                if(A==0||B==0)begin work_a<=A|B;work_b<=A|B;end
                else begin work_a<=A;work_b<=B;end
            end
        end
    end
endmodule
