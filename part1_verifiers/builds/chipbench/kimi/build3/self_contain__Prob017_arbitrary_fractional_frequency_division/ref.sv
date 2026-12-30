module RefModule(input clk_in,rst,output logic clk_out);
    parameter M_N=8'd87,c89=8'd24;parameter div_e=5'd8,div_o=5'd9;
    logic[4:0]period_count;logic[7:0]cycle_count;logic odd_period;
    wire[4:0]divisor=odd_period?div_o:div_e;
    always @(posedge clk_in or negedge rst)begin
        if(!rst)begin clk_out<=0;period_count<=0;cycle_count<=0;odd_period<=0;end
        else begin
            clk_out<=(period_count<=((divisor>>2)+1));
            if(period_count==divisor-1)begin
                period_count<=0;
                if(cycle_count==c89-1)begin odd_period<=~odd_period;cycle_count<=cycle_count+1;end
                else if(cycle_count==M_N-1)begin odd_period<=~odd_period;cycle_count<=0;end
                else cycle_count<=cycle_count+1;
            end else period_count<=period_count+1;
        end
    end
endmodule
