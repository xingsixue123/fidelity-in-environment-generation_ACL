module RefModule(input clk_in,rst,output reg clk_out);
    localparam [7:0] M_N=87,c89=24;
    reg [7:0] cyc_cnt;
    reg [3:0] in_count;
    reg odd_period;
    wire [3:0] div=odd_period?9:8;
    always @(posedge clk_in or negedge rst)begin
        if(!rst)begin clk_out<=0;cyc_cnt<=0;in_count<=0;odd_period<=0;end
        else begin
            clk_out<=(in_count<=((div>>2)+1));
            if(in_count==div-1)begin
                in_count<=0;
                if(cyc_cnt==M_N-1)cyc_cnt<=0;else cyc_cnt<=cyc_cnt+1;
                if(cyc_cnt==c89-1||cyc_cnt==M_N-1)odd_period<=~odd_period;
            end else in_count<=in_count+1;
        end
    end
endmodule
