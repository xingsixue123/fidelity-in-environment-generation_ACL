`default_nettype wire

// Reference model of the multi-cycle 16-bit CPU (self-contained: does not use the
// candidate-provided Control/RF/ALU modules nor their `define macros).
//
// Timing:
//   FETCH : readM=1, address=PC; leaves on the edge where inputReady=1 (IR <= data)
//   EXEC  : readM=0, address=PC; non-memory instruction: next edge writes RF, PC, num_inst
//           and returns to FETCH.  HLT -> HALT.  LWD/SWD -> MEM.
//   MEM   : address=rs+simm; LWD: readM=1 / SWD: data bus driven with rt;
//           on the edge with inputReady=1 the access completes (RF write for LWD,
//           PC/num_inst update) and FETCH starts.
//   HALT  : readM=0; address / num_inst partially don't care (PC or PC+1, count or count+1).
// The testbench treats the memory-instruction window as flexible (see test.sv).
module RefModule (
    output        readM,
    output [15:0] address,
    inout  [15:0] data,
    input         inputReady,
    input         reset_n,
    input         clk,
    output [15:0] num_inst,
    output [15:0] output_port
);
    localparam [1:0] ST_FETCH = 2'd0, ST_EXEC = 2'd1, ST_MEM = 2'd2, ST_HALT = 2'd3;

    reg  [1:0]  state;
    reg  [15:0] pc;
    reg  [15:0] ir;
    reg  [15:0] cnt;
    reg  [15:0] gpr0, gpr1, gpr2, gpr3;

    wire [3:0]  op   = ir[15:12];
    wire [1:0]  rs   = ir[11:10];
    wire [1:0]  rt   = ir[9:8];
    wire [1:0]  rd   = ir[7:6];
    wire [5:0]  fn   = ir[5:0];
    wire [15:0] simm = {{8{ir[7]}}, ir[7:0]};

    reg  [15:0] va, vb;
    always @* begin
        case (rs)
            2'd0: va = gpr0;
            2'd1: va = gpr1;
            2'd2: va = gpr2;
            default: va = gpr3;
        endcase
        case (rt)
            2'd0: vb = gpr0;
            2'd1: vb = gpr1;
            2'd2: vb = gpr2;
            default: vb = gpr3;
        endcase
    end

    wire is_r   = (op == 4'd15);
    wire is_lwd = (op == 4'd7);
    wire is_swd = (op == 4'd8);
    wire is_mem = is_lwd | is_swd;
    wire is_hlt = is_r & (fn == 6'd29);
    wire is_wwd = is_r & (fn == 6'd28);

    wire [15:0] pc1   = pc + 16'd1;
    wire [15:0] maddr = va + simm;

    // register write / next PC of non-memory instructions
    reg        wen;
    reg [1:0]  wsel;
    reg [15:0] wval;
    reg [15:0] npc;
    always @* begin
        wen  = 1'b0;
        wsel = rt;
        wval = 16'd0;
        npc  = pc1;
        case (op)
            4'd15: begin
                wsel = rd;
                case (fn)
                    6'd0:  begin wen = 1'b1; wval = va + vb;            end // ADD
                    6'd1:  begin wen = 1'b1; wval = va - vb;            end // SUB
                    6'd2:  begin wen = 1'b1; wval = va & vb;            end // AND
                    6'd3:  begin wen = 1'b1; wval = va | vb;            end // ORR
                    6'd4:  begin wen = 1'b1; wval = ~va;                end // NOT
                    6'd5:  begin wen = 1'b1; wval = ~va + 16'd1;        end // TCP
                    6'd6:  begin wen = 1'b1; wval = {va[14:0], 1'b0};   end // SHL
                    6'd7:  begin wen = 1'b1; wval = {va[15], va[15:1]}; end // SHR (arithmetic)
                    6'd25: begin npc = va;                              end // JPR
                    6'd26: begin wen = 1'b1; wval = pc1; npc = va;      end // JRL
                    default: ;  // WWD / HLT: no register write (others never exercised)
                endcase
            end
            4'd4: begin wen = 1'b1; wval = va + simm;          end // ADI
            4'd5: begin wen = 1'b1; wval = va | simm;          end // ORI (sign-extended imm)
            4'd6: begin wen = 1'b1; wval = {ir[7:0], 8'h00};   end // LHI
            4'd0: begin if (va != vb) npc = pc + simm;         end // BNE
            4'd1: begin if (va == vb) npc = pc + simm;         end // BEQ
            4'd2: begin if (!va[15] && (va != 16'd0)) npc = pc + simm; end // BGZ
            4'd3: begin if (va[15]) npc = pc + simm;           end // BLZ
            4'd9: begin npc = {pc[15:12], ir[11:0]};           end // JMP
            4'd10: begin                                           // JAL
                npc  = {pc[15:12], ir[11:0]};
                wen  = 1'b1;
                wsel = 2'd3;
                wval = pc1;
            end
            default: ;  // LWD/SWD handled in ST_MEM
        endcase
    end

    task ref_wr(input [1:0] sel, input [15:0] v);
        case (sel)
            2'd0: gpr0 <= v;
            2'd1: gpr1 <= v;
            2'd2: gpr2 <= v;
            default: gpr3 <= v;
        endcase
    endtask

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= ST_FETCH;
            pc    <= 16'd0;
            ir    <= 16'd0;
            cnt   <= 16'd0;
            gpr0  <= 16'd0;
            gpr1  <= 16'd0;
            gpr2  <= 16'd0;
            gpr3  <= 16'd0;
        end else begin
            case (state)
                ST_FETCH: begin
                    if (inputReady) begin
                        ir    <= data;
                        state <= ST_EXEC;
                    end
                end
                ST_EXEC: begin
                    if (is_hlt) begin
                        state <= ST_HALT;
                    end else if (is_mem) begin
                        state <= ST_MEM;
                    end else begin
                        if (wen) ref_wr(wsel, wval);
                        pc    <= npc;
                        cnt   <= cnt + 16'd1;
                        state <= ST_FETCH;
                    end
                end
                ST_MEM: begin
                    if (inputReady) begin
                        if (is_lwd) ref_wr(rt, data);
                        pc    <= pc1;
                        cnt   <= cnt + 16'd1;
                        state <= ST_FETCH;
                    end
                end
                default: ;  // ST_HALT: stay until reset
            endcase
        end
    end

    // after HLT: PC and num_inst may or may not have been advanced past the HLT
    wire [15:0] pc_dc  = pc ^ pc1;
    wire [15:0] cnt_dc = cnt ^ (cnt + 16'd1);

    assign readM       = reset_n & ((state == ST_FETCH) | ((state == ST_MEM) & is_lwd));
    assign address     = (reset_n !== 1'b1)  ? 16'hxxxx :
                         (state == ST_HALT)  ? ((pc & ~pc_dc) | (16'hxxxx & pc_dc)) :
                         (state == ST_MEM)   ? maddr : pc;
    assign num_inst    = (state == ST_HALT)  ? ((cnt & ~cnt_dc) | (16'hxxxx & cnt_dc)) : cnt;
    assign data        = ((state == ST_MEM) & is_swd) ? vb : 16'hzzzz;
    assign output_port = ((state == ST_EXEC) & is_wwd) ? va : 16'hzzzz;

endmodule
