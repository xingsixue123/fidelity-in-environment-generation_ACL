module RefModule(input logic clk_in,rst,output logic clk_out);
    localparam M_N=8'd87;localparam c89=8'd24;
    logic [6:0] cycle_count;logic [3:0] period_count;logic odd;
    wire [3:0] divisor=odd?4'd9:4'd8;
    always_ff @(posedge clk_in or negedge rst)begin
        if(!rst)begin cycle_count<=0;period_count<=0;odd<=0;clk_out<=0;end
        else begin
            clk_out<=(period_count<=((divisor>>2)+1));
            if(period_count==divisor-1)period_count<=0;else period_count<=period_count+1'b1;
            if(cycle_count==c89-1)begin odd<=1;cycle_count<=cycle_count+1'b1;end
            else if(cycle_count==M_N-1)begin odd<=0;cycle_count<=0;end
            else cycle_count<=cycle_count+1'b1;
        end
    end
endmodule
