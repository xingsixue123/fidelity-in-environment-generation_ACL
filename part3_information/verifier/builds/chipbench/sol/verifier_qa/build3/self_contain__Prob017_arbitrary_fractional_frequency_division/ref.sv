module RefModule (input wire clk_in, input wire rst, output logic clk_out);
integer cyc_cnt,per_cnt; logic [3:0] div; always @(posedge clk_in or negedge rst) if(!rst) begin cyc_cnt<=0;per_cnt<=0;div<=8;clk_out<=0;end else begin clk_out<=per_cnt<=((div>>2)+1); if(per_cnt==div-1) per_cnt<=0; else per_cnt<=per_cnt+1; if(cyc_cnt==86) cyc_cnt<=0; else cyc_cnt<=cyc_cnt+1; if(cyc_cnt==23) div<=9; if(cyc_cnt==86) div<=8; end
endmodule
